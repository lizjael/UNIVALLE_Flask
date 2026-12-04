import os
from contextlib import contextmanager
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(__file__),".env"))
NODES={1:('Cochabamba','CBB','26.96.71.1'),2:('La Paz','LPZ','26.196.183.15'),3:('Santa Cruz','SCZ','26.95.81.140')}
MODES={'hom':'Homogénea','het':'Heterogénea'}

def engine(mode,node):
    if mode not in MODES or node not in NODES: raise ValueError('Escenario o nodo inválido')
    return 'PostgreSQL' if mode=='het' and node==3 else 'SQL Server'

def required(key):
    value=os.getenv(key)
    if not value: raise RuntimeError('Falta configurar '+key)
    return value

def escaped(value):
    return '{'+str(value).replace('}','}}')+'}'

@contextmanager
def connection(mode,node,write=False):
    kind=engine(mode,node)
    _,key,default=NODES[node]
    host=os.getenv(key+'_HOST',default)
    database='academica_'+mode
    if kind=='PostgreSQL':
        import psycopg2
        cn=psycopg2.connect(host=host,port=5432,dbname=database,user=os.getenv('PG_USER','academica_app'),password=required('PG_PASSWORD'),connect_timeout=5,sslmode=os.getenv('PG_SSLMODE','prefer'),options='-c statement_timeout=15000')
        cn.autocommit=not write
    else:
        import pyodbc
        pw=required('SCZ_SQL_PASSWORD' if node==3 else key+'_PASSWORD')
        cs={'DRIVER':os.getenv('SQL_DRIVER','ODBC Driver 18 for SQL Server'),'SERVER':host+',1433','DATABASE':database,'UID':os.getenv('SQL_USER','academica_app'),'PWD':pw,'Encrypt':'yes','TrustServerCertificate':os.getenv('SQL_TRUST_CERT','yes')}
        cn=pyodbc.connect(';'.join(k+'='+escaped(v) for k,v in cs.items()),timeout=5,autocommit=not write)
        cn.timeout=20
    try:
        yield cn
        if write: cn.commit()
    except Exception:
        if write:
            try: cn.rollback()
            except Exception: pass
        raise
    finally:
        cn.close()

def fetch(cn,sql,params=()):
    cur=cn.cursor()
    try:
        cur.execute(sql,params) if params else cur.execute(sql)
        keys=[c[0].lower() for c in cur.description]
        return [dict(zip(keys,r)) for r in cur.fetchall()]
    finally:
        cur.close()

def query(mode,node,sql,params=()):
    with connection(mode,node) as cn:
        return fetch(cn,sql,params)

def insert_enrollment(mode,node,ident,student,subject,term):
    kind=engine(mode,node)
    mark='%s' if kind=='PostgreSQL' else '?'
    schema='public' if kind=='PostgreSQL' else 'dbo'
    with connection(mode,node,write=True) as cn:
        cur=cn.cursor()
        cur.execute(f'INSERT INTO {schema}.inscripcion (id_inscripcion,id_estudiante,asignatura,gestion) VALUES ({",".join([mark]*4)})',(ident,student,subject,term))
