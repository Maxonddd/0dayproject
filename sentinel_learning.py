import argparse, sqlite3, re, math, hashlib, json
from pathlib import Path
from datetime import datetime, timezone
import pandas as pd
import joblib
from sklearn.feature_extraction import FeatureHasher
from sklearn.linear_model import SGDClassifier
from sklearn.metrics import classification_report

BASE = ['Time','Area','System','Sub System','Info Type','Status','Info','Deviation','IP Type','IP']
LABELS = ['Label','Scenario ID','Scenario Type']
NUM = re.compile(r'(?<![\w.])[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?')
PAIR = re.compile(r'([\w.-]+)\s*=\s*([-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)(?![\w.])')

def features(frame):
    for row in frame[BASE].itertuples(index=False, name=None):
        time, area, system, sub, kind, status, info, dev, iptype, ip = row
        f = {f'{k}={v}':1.0 for k,v in zip(['area','system','sub','kind','status','iptype'],[area,system,sub,kind,status,iptype])}
        f[f'context={system}|{sub}|{kind}|{status}'] = 1.0
        f[f'network={str(ip).rsplit(".",1)[0]}'] = 1.0
        if pd.isna(dev): f['deviation_missing']=1.0
        else:
            v=float(dev); f['deviation_log']=math.log1p(abs(v)); f[f'deviation_bin={int(math.log2(1+abs(v)))}']=1.0
        for key,val in PAIR.findall(str(info)):
            v=float(val)
            if math.isfinite(v):
                f[f'num:{key}']=math.copysign(math.log1p(abs(v)),v)
                f[f'bin:{key}:{math.floor(math.log2(1+abs(v)))}']=1.0
        cleaned=NUM.sub(' NUM ',str(info).lower())
        words=re.findall(r'[a-z_][a-z_0-9-]*',cleaned)
        for word in words: f['word:'+word]=1.0
        for a,b in zip(words,words[1:]): f['pair:'+a+' '+b]=1.0
        yield f

def read_csv(path, labeled):
    df=pd.read_csv(path, dtype={'Scenario ID':str} if labeled else None)
    required=BASE+(LABELS if labeled else [])
    if not set(required)<=set(df.columns): raise ValueError('Missing CSV columns')
    return df[required]

def store(conn,df,table,path):
    digest=hashlib.sha256(Path(path).read_bytes()).hexdigest()
    df=df.copy(); df.insert(0,'row_number',range(1,len(df)+1)); df.insert(0,'batch_id',digest)
    stage=table+'_stage'
    df.to_sql(stage,conn,if_exists='replace',index=False,chunksize=5000)
    cols=', '.join('"'+c+'"' for c in df.columns)
    with conn:
        conn.execute(f'CREATE TABLE IF NOT EXISTS {table} AS SELECT * FROM {stage} WHERE 0')
        conn.execute(f'CREATE UNIQUE INDEX IF NOT EXISTS {table}_key ON {table}(batch_id,row_number)')
        conn.execute(f'INSERT OR IGNORE INTO {table} ({cols}) SELECT {cols} FROM {stage}')
        conn.execute(f'DROP TABLE {stage}')
    return digest

def target(df):
    return df['Label'].astype(str)+'|'+df['Scenario Type'].fillna('').astype(str)

def fit(X,y):
    return SGDClassifier(loss='log_loss',class_weight='balanced',max_iter=25,tol=1e-3,random_state=42).fit(X,y)

def main():
    p=argparse.ArgumentParser(); p.add_argument('mode',choices=['train','predict']); p.add_argument('csv'); p.add_argument('--db',default='backend/database/sentinel.db'); p.add_argument('--model',default='backend/ml/sentinel_model.joblib'); a=p.parse_args()
    if not Path(a.db).is_file(): raise FileNotFoundError(a.db)
    conn=sqlite3.connect(a.db,timeout=60)
    try:
        if a.mode=='train':
            df=read_csv(a.csv,True); batch=store(conn,df,'ml_training_logs',a.csv)
            df=pd.read_sql_query('SELECT * FROM ml_training_logs WHERE batch_id=? ORDER BY row_number',conn,params=(batch,))
            h=FeatureHasher(n_features=2**18,input_type='dict'); X=h.transform(features(df)); y=target(df)
            days=pd.to_datetime(df['Time']).dt.normalize(); cutoff=days.max()-pd.Timedelta(days=1); train=(days<cutoff).to_numpy(); test=~train
            if not train.any() or not test.any(): raise ValueError('Need multiple days for time validation')
            # Exclude training rows belonging to scenarios present in validation.
            held=set(df.loc[test,'Scenario ID'].dropna()); train = train & ~df['Scenario ID'].isin(held).to_numpy()
            m=fit(X[train],y[train]); print('TEMPORAL HOLDOUT (last two days):'); print(classification_report(y[test],m.predict(X[test]),zero_division=0))
            m=fit(X,y); joblib.dump((h,m,batch),a.model,compress=3); print('[TRAINED]',len(df), 'rows')
        else:
            df=read_csv(a.csv,False); h,m,version=joblib.load(a.model); X=h.transform(features(df)); probs=m.predict_proba(X); idx=probs.argmax(axis=1); scores=probs.max(axis=1); labels=[m.classes_[i].split('|',1) for i in idx]
            df['predicted_label']=[v[0] for v in labels]; df['predicted_scenario_type']=[v[1] or None for v in labels]; df['model_score']=scores; df['needs_review']=(scores<0.70).astype(int); df['model_version']=version; df['predicted_at']=datetime.now(timezone.utc).isoformat(); df['predicted_scenario_id']=None
            store(conn,df,'ml_classified_logs',a.csv); print(df['predicted_label'].value_counts()); print('[REVIEW]',int(df.needs_review.sum())); print('[CLASSIFIED]',len(df))
    finally: conn.close()
if __name__=='__main__': main()
