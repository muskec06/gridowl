# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
import pandas as pd, numpy as np, lightgbm as lgb, warnings, sys
warnings.filterwarnings('ignore')
d=pd.read_pickle('tum.pkl'); a=pd.read_pickle('arch.pkl'); h=pd.read_pickle('hf.pkl')
d=d[:'2026-12-28 23:00']; c=d.consumption.copy()
idx=d.index; N=len(idx); cv=c.values
ren={'temperature_2m':'temperature','relative_humidity_2m':'relative_humidity','wind_speed_10m':'wind_speed'}
a=a.rename(columns=ren).reindex(idx); h=h.rename(columns=ren).reindex(idx)
hol=d.is_holiday.values.astype(float)
# fuller holiday calendar (official fixed + religious 2023-2026)
fixed=['01-01','04-23','05-01','05-19','07-15','08-30','10-29']
rel=['2023-04-21','2023-04-22','2023-04-23','2023-06-28','2023-06-29','2023-06-30','2023-07-01','2024-04-10','2024-04-11','2024-04-12','2024-06-16','2024-06-17','2024-06-18','2024-06-19','2025-03-30','2025-03-31','2025-04-01','2025-06-06','2025-06-07','2025-06-08','2025-06-09','2026-03-20','2026-03-21','2026-03-22','2026-05-27','2026-05-28','2026-05-29','2026-05-30']
ds=pd.Series(idx.strftime('%m-%d'),index=idx); hol2=(ds.isin(fixed)|pd.Series(idx.strftime('%Y-%m-%d'),index=idx).isin(rel)).values.astype(float)
def met(y,p):
    y=np.asarray(y);p=np.asarray(p); return dict(MAPE=round(np.mean(np.abs(y-p)/y)*100,2),MAE=round(np.mean(np.abs(y-p)),3),bias=round((p.sum()-y.sum())/y.sum()*100,2))
days=pd.date_range('2026-01-01','2026-12-28',freq='D') if len(sys.argv)<2 else pd.date_range(sys.argv[1],sys.argv[2],freq='D')
pos=pd.Series(np.arange(N),index=idx)
tgt=np.concatenate([pos[dd:dd+pd.Timedelta(hours=23)].values for dd in days]); issue=np.repeat([pos[dd]-18 for dd in days],24)  # last actual = D-1 06:00
Y=cv[tgt]; res={}
res['naive lag48']=cv[tgt-48]; res['naive lag168']=cv[tgt-168]
# ---------- direct features
def direct_feats(W,holv,extra=True):
    t=np.arange(N); hr=idx.hour.values; F={}
    F['hour']=hr; F['dow']=idx.dayofweek.values; doy=idx.dayofyear.values
    F['doy_s']=np.sin(2*np.pi*doy/366); F['doy_c']=np.cos(2*np.pi*doy/366)
    F['hol']=holv; F['hol_prev']=np.roll(holv,24); F['hol_next']=np.roll(holv,-24)
    for k in ['temperature','apparent_temperature','relative_humidity','wind_speed']: F[k]=W[k].values
    if extra:
        for k in ['shortwave_radiation','cloud_cover','dew_point_2m']: F[k]=W[k].values
        T=W['temperature']; F['t_roll24']=T.rolling(24).mean().values; F['t_roll72']=T.rolling(72).mean().values
        F['t_daymax']=T.groupby(idx.date).transform('max').values; F['t_daymin']=T.groupby(idx.date).transform('min').values
        F['cdd']=np.clip(T.values-20,0,None); F['hdd']=np.clip(14-T.values,0,None)
        F['t_d48']=T.values-T.shift(48).values; F['t_d168']=T.values-T.shift(168).values
    s=pd.Series(cv,index=idx)
    F['l48']=s.shift(48).values; F['l72']=s.shift(72).values; F['l168']=s.shift(168).values; F['l336']=s.shift(336).values
    st=np.stack([s.shift(24*k).values for k in range(2,9)]); F['m7']=np.nanmean(st,0); F['mx7']=np.nanmax(st,0); F['mn7']=np.nanmin(st,0)
    dm=s.resample('D').mean(); dmh=dm.reindex(idx.normalize()).values
    F['dmean_d2']=pd.Series(dmh,index=idx).shift(48).values; F['dmean_d3']=pd.Series(dmh,index=idx).shift(72).values; F['dmean_w']=pd.Series(dmh,index=idx).shift(48).rolling(24*7).mean().values
    night=s.where(s.index.hour<=6).resample('D').mean(); nv=night.reindex(idx.normalize()).values
    F['night_d1']=pd.Series(nv,index=idx).shift(24).values; F['night_d2']=pd.Series(nv,index=idx).shift(48).values
    F['night_ratio']=F['night_d1']/F['night_d2']
    return pd.DataFrame(F,index=idx)
def run_direct(X,name,ratio=False,obj='l1',retrain=True,train_start='2023-01-08',seeds=1):
    P=np.full(len(tgt),np.nan); base=X['m7'].values
    yy=cv/base if ratio else cv
    months=sorted(set((idx[tgt].year*100+idx[tgt].month)))
    mdl=None
    for ym in months:
        m0=pd.Timestamp(year=ym//100,month=ym%100,day=1)
        sel=(idx[tgt]>=m0)&(idx[tgt]<m0+pd.offsets.MonthBegin(1))
        if mdl is None or retrain:
            tr=(idx>=train_start)&(idx<m0-pd.Timedelta(days=2))&~np.isnan(yy)&X.notna().all(axis=1).values
            mdl=[lgb.LGBMRegressor(n_estimators=400,learning_rate=0.06,n_jobs=1,num_leaves=48,min_child_samples=30,subsample=0.8,subsample_freq=1,colsample_bytree=0.8,objective=obj,verbose=-1,seed=sd).fit(X[tr],yy[tr]) for sd in range(seeds)]
        print(name,ym,flush=True); p=np.mean([m.predict(X.iloc[tgt[sel]]) for m in mdl],0)
        P[sel]=p*base[tgt[sel]] if ratio else p
    res[name]=P; return P
# ---------- current-approach emulation (recursive, their features)
def their_feats_frame(W,holv):
    s=pd.Series(cv,index=idx); F=pd.DataFrame(index=idx)
    for k in ['temperature','relative_humidity','wind_speed','apparent_temperature']: F[k]=W[k].values
    F['is_holiday']=holv
    F['hour']=idx.hour; F['dayofweek']=idx.dayofweek; F['quarter']=idx.quarter; F['month']=idx.month; F['year']=idx.year; F['dayofyear']=idx.dayofyear; F['weekofyear']=idx.isocalendar().week.astype(int).values
    F['hour_sin']=np.sin(2*np.pi*F.hour/24); F['hour_cos']=np.cos(2*np.pi*F.hour/24); F['dayofyear_sin']=np.sin(2*np.pi*F.dayofyear/366); F['dayofyear_cos']=np.cos(2*np.pi*F.dayofyear/366)
    F['lag24']=s.shift(24); F['lag48']=s.shift(48); F['lag168']=s.shift(168)
    r=s.shift(1).rolling(24); F['rm']=r.mean(); F['rs']=r.std(); F['rmin']=r.min(); F['rmax']=r.max()
    return F
def run_recursive(Wtrain,Wpred,holv,name,train_end='2025-07-01',retrain=False):
    Ft=their_feats_frame(Wtrain,holv); Fp=their_feats_frame(Wpred,holv); cols=list(Ft.columns); li=[cols.index(x) for x in ['lag24','lag48','lag168','rm','rs','rmin','rmax']]
    P=np.full(len(tgt),np.nan); mdl=None; cur=None
    for i,dd in enumerate(days):
        m0=dd.replace(day=1)
        if mdl is None or (retrain and m0!=cur):
            te=pd.Timestamp(train_end) if not retrain else m0-pd.Timedelta(days=2)
            tr=(idx<te)&Ft.notna().all(axis=1).values
            mdl=lgb.LGBMRegressor(n_estimators=400,learning_rate=0.06,n_jobs=1,num_leaves=48,objective='regression_l1',subsample=0.8,subsample_freq=1,colsample_bytree=0.8,verbose=-1,seed=42).fit(Ft[tr].values,cv[tr]); cur=m0
        p0=pos[dd]; s=cv.copy(); last=p0-18
        base=Fp.values
        for t in range(last+1,p0+24):
            x=base[t].copy(); w=s[t-24:t]
            x[li]=[s[t-24],s[t-48],s[t-168],w.mean(),w.std(ddof=1),w.min(),w.max()]
            s[t]=mdl.predict(x.reshape(1,-1))[0]
        P[i*24:(i+1)*24]=s[p0:p0+24]
        if i%60==0: print(name[:10],i,flush=True)
    res[name]=P; return P
stored=d[['temperature','relative_humidity','wind_speed','apparent_temperature']]
mode=sys.argv[3] if len(sys.argv)>3 else 'all'
if mode in('all','rec'):
    run_recursive(a,stored,hol,'A existing approach: model to 2025-07, recursive, stored weather')
    run_recursive(a,h,hol,'B same + refreshed weather forecast')
    run_recursive(a,h,hol2,'C same + monthly retrain + full holidays',retrain=True)
if mode in('all','dir'):
    Xh=direct_feats(h,hol2); Xa=direct_feats(a,hol2); Xs=direct_feats(h,hol2,extra=False)
    run_direct(Xs,'D direct model, basic weather')
    p1=run_direct(Xh,'E direct model, rich weather')
    p2=run_direct(Xh,'F ratio target (y / 7-day mean)',ratio=True)
    p3=run_direct(Xh,'G direct, L2 objective',obj='l2')
    res['H ensemble E+F+G']=(p1+p2+p3)/3
    run_direct(Xa,'I E with actual weather (upper bound)')
out=pd.DataFrame(res,index=idx[tgt]); out['y']=Y; out.to_pickle(f'res_{mode}_{days[0].year}.pkl')
for k,v in res.items(): print(f'{k:60s}',met(Y,v),'daily energy MAPE',round((out[k].resample("D").sum()-out.y.resample("D").sum()).abs().div(out.y.resample("D").sum()).mean()*100,2))
