# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
import pandas as pd, numpy as np, warnings
warnings.filterwarnings('ignore')
d=pd.read_csv('data/private/consumption_weather.csv',sep=';',decimal=',')
d.columns=[c.strip() for c in d.columns]; d=d.rename(columns={d.columns[0]:'time'})
d['time']=pd.to_datetime(d['time'],format='mixed',dayfirst=True); d=d.set_index('time').sort_index()
print(d.shape,d.index.min(),d.index.max(),'dups',d.index.duplicated().sum())
full=pd.date_range(d.index.min(),d.index.max(),freq='h'); print('missing hours',len(full.difference(d.index)))
c=d.consumption; print('cons nonnull',c.notna().sum(),'last',c.last_valid_index(),'nan inside',c[:c.last_valid_index()].isna().sum())
print(d.data_type.value_counts(dropna=False).to_dict()); f=d[d.data_type=='forecast']; print('forecast rows span',f.index.min(),f.index.max()); ar=d[d.data_type=='archive']; print('archive rows',ar.index.min(),ar.index.max())
d.to_pickle('tum.pkl')
a=pd.read_pickle('arch.pkl'); h=pd.read_pickle('hf.pkl')
m={'temperature':'temperature_2m','relative_humidity':'relative_humidity_2m','wind_speed':'wind_speed_10m','apparent_temperature':'apparent_temperature'}
j=d.join(a,rsuffix='_a').join(h,rsuffix='_h')
j=j[:'2026-12-28']
print('--- stored vs archive(actual) and vs historical-forecast, by year: MAE, bias, corr, best lag shift(h)')
for y in [2023,2024,2025,2026]:
    jj=j.loc[str(y)]
    for k,v in m.items():
        s=jj[k]; A=jj[v]; H=jj[v+'_h']
        best=min(range(-4,5),key=lambda L:(s-A.shift(L)).abs().mean())
        print(y,k,'vsArch MAE',round((s-A).abs().mean(),2),'bias',round((s-A).mean(),2),'| vsHF MAE',round((s-H).abs().mean(),2),'| exact==arch',round((s.round(1)==A.round(1)).mean(),2),'exact==hf',round((s.round(1)==H.round(1)).mean(),2),'bestshift',best)
print('--- hour of daily max temp (stored) by year'); 
t=j.temperature
for y in [2023,2024,2025,2026]:
    x=t.loc[str(y)]; hh=x.groupby(x.index.date).apply(lambda s:s.idxmax().hour); print(y,hh.value_counts().sort_index().loc[11:17].to_dict())
print('--- 2026 monthly MAE temp stored vs arch'); x=j.loc['2026']; print(((x.temperature-x.temperature_2m).abs().groupby(x.index.month).mean()).round(2).to_dict())
print('HF vs arch temp MAE 2026',round((x.temperature_2m_h-x.temperature_2m).abs().mean(),2))
# consumption quality
cc=c.dropna()
same=(cc==cc.shift(24)); runs=same.groupby(cc.index.date).sum(); print('days with >=12 hours identical to prev day:',(runs>=12).sum(), list(map(str,runs[runs>=12].index[-12:])))
r=cc/cc.rolling(168,center=True,min_periods=48).median().groupby(cc.index.hour).transform(lambda s:s)  # rough
hm=cc.groupby([cc.index.hour]).transform('median')
dev=(cc-cc.shift(168)).abs()/cc.shift(168)
print('hours deviating >40% from last week by year',dev[dev>0.4].groupby(dev[dev>0.4].index.year).count().to_dict())
print('holiday days by year',d.is_holiday.groupby(d.index.date).max().groupby(lambda x:x.year).sum().to_dict())
hol=d[d.is_holiday==1]; print('holiday vs normal mean cons 2024-26',round(hol.consumption['2024':].mean(),2),round(d[d.is_holiday==0].consumption['2024':].mean(),2))
print('yearly mean',cc.groupby(cc.index.year).mean().round(2).to_dict())
dm=cc.resample('D').mean(); td=a.temperature_2m.resample('D').mean()
z=pd.concat([dm,td],axis=1).dropna(); z.columns=['c','t']; z['b']=pd.cut(z.t,[-10,5,10,15,20,25,30,40]); print(z.groupby('b').c.mean().round(2).to_dict())
