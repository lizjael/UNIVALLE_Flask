"""Planificación de lecturas y degradación explícita, sin dependencias de drivers."""
PHYSICAL=('academic','enroll','grades','replicas')

def collect_views(statuses, views, read_view, log_failure=lambda v,e: None):
    online={s['node'] for s in statuses if s['ok']}
    vertical={k:v for s in statuses for k,v in s.get('extra',{}).items()}
    errors=[t for s in statuses for t in s.get('extra_errors',[])]
    g={}; sources={}; global_failed=False
    for k,v in views.items():
        dependencies={1,2} if k=='vertical' else {1,2,3}
        if not dependencies <= online or (k!='vertical' and global_failed):
            errors.append(v+' (omitida: dependencia no disponible o fallo anterior)')
            continue
        try:
            g[k]=read_view(v); sources[k]='central'
        except Exception as exc:
            log_failure(v,exc); errors.append(v+' (falló)')
            if k!='vertical': global_failed=True
    for k in PHYSICAL:
        if k not in g and online:
            g[k]=[dict(row,nodo_origen=s['node']) for s in statuses if s['ok'] for row in s['data'][k]]
            sources[k]='local_partial' if len(online)<3 else 'local_all'
    return g,sources,errors,vertical
