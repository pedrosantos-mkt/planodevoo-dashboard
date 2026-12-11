# Coleta Meta (anúncio × dia) + HubSpot (form LIVE - Plano de Voo 2027) das campanhas [PLANODEVOO]
import requests, os, json, time, datetime as dt
AQUI = os.path.dirname(os.path.abspath(__file__)); RAW = os.path.join(AQUI, 'raw'); os.makedirs(RAW, exist_ok=True)
CFG = json.load(open(os.path.join(AQUI, 'metas.json')))
TZ = dt.timezone(dt.timedelta(hours=-3))
G = 'https://graph.facebook.com/v21.0/'
def tok(env, arq):
    return os.environ.get(env) or open(os.path.expanduser(arq)).read().strip()
T = tok('META_TOKEN', '~/.config/meta/token')
H = {'Authorization': 'Bearer ' + tok('HUBSPOT_TOKEN', '~/.config/hubspot/token')}
ACC = CFG['conta']; FILTRO = CFG['filtro_campanha']

def meta(url, p, tentativas=8):
    out = []
    while url:
        for tent in range(tentativas):
            try:
                r = requests.get(url, params=p, timeout=180).json()
            except Exception as e:
                print('rede', e); time.sleep(15); continue
            if 'error' in r:
                e = r['error']; print('meta erro', e.get('code'), e.get('message'))
                if e.get('code') in (1, 2, 4, 17, 80004, 613) or e.get('is_transient'):
                    time.sleep(min(300, 30 * (tent + 1))); continue
                raise SystemExit(1)
            break
        else:
            raise SystemExit('Meta não respondeu')
        out += r['data']; url = r.get('paging', {}).get('next'); p = None
    return out

hoje = dt.datetime.now(TZ).date()
ini = CFG['inicio']; fim = min(hoje.isoformat(), CFG['fim'])
filt = json.dumps([{'field': 'campaign.name', 'operator': 'CONTAIN', 'value': FILTRO}])
ins = meta(G + ACC + '/insights', {'access_token': T, 'level': 'ad', 'time_increment': 1, 'limit': 500,
      'fields': 'campaign_id,campaign_name,adset_name,ad_id,ad_name,spend,impressions,inline_link_clicks,actions',
      'time_range': json.dumps({'since': ini, 'until': fim}), 'filtering': filt})
print('insights', len(ins))
# Anúncios: chamada leve (a pesada estourava o limite 80004 da conta) + creatives pelos ids.
# Se a Meta não liberar, reaproveita página/miniatura da versão publicada em vez de parar tudo.
anterior = None
try:
    ads = meta(G + ACC + '/ads', {'access_token': T, 'limit': 200, 'filtering': filt,
          'fields': 'name,effective_status,campaign_id,creative{id}'}, tentativas=6)
    cids = list({a['creative']['id'] for a in ads if a.get('creative')})
    det = {}
    for i in range(0, len(cids), 25):
        for tent in range(4):
            try:
                j = requests.get(G, params={'access_token': T, 'ids': ','.join(cids[i:i+25]), 'thumbnail_width': 400, 'thumbnail_height': 400,
                    'fields': 'thumbnail_url,object_story_spec{link_data{link}},asset_feed_spec{link_urls},effective_instagram_media_id,effective_object_story_id'}, timeout=60).json()
            except Exception as e:
                print('creatives', e); time.sleep(20); continue
            if 'error' in j:
                print('creatives erro', j['error'].get('code')); time.sleep(60 * (tent + 1)); continue
            det.update({k: v for k, v in j.items() if isinstance(v, dict)}); break
    for a in ads:
        c = a.get('creative') or {}
        d = det.get(c.get('id'), {})
        c.update({k: v for k, v in d.items() if k != 'thumbnail_url'})
        if d.get('thumbnail_url'): c['thumb400'] = d['thumbnail_url']
    # link do post do anúncio no Instagram (permalink da mídia), para abrir pelo painel
    mids = list({v.get('effective_instagram_media_id') for v in det.values() if v.get('effective_instagram_media_id')})
    perm = {}
    for i in range(0, len(mids), 25):
        try:
            j = requests.get(G, params={'access_token': T, 'ids': ','.join(mids[i:i+25]), 'fields': 'permalink'}, timeout=60).json()
            perm.update({k: v['permalink'] for k, v in j.items() if isinstance(v, dict) and v.get('permalink')})
        except Exception as e:
            print('permalinks', e)
    for a in ads:
        c = a.get('creative') or {}
        if perm.get(c.get('effective_instagram_media_id')): c['ig'] = perm[c['effective_instagram_media_id']]
        if c.get('effective_object_story_id'): c['fb'] = 'https://www.facebook.com/' + c['effective_object_story_id']
    print('anúncios', len(ads), 'creatives', len(det), 'links IG', len(perm))
except SystemExit:
    print('anúncios indisponíveis: usando página/miniatura da versão publicada')
    ads = []
    try:
        pub = requests.get('https://planodevoo-dashboard.vercel.app/data.json', timeout=60).json()
        anterior = {'ad_pag': pub.get('ad_pag', {}), 'cre': pub.get('cre', {})}
    except Exception as e:
        print('sem versão publicada', e)
        raise SystemExit(1)

# investimento e cliques por estado (breakdown region), por dia; se a Meta não liberar, usa o publicado
geo = None
try:
    geo = meta(G + ACC + '/insights', {'access_token': T, 'level': 'account', 'breakdowns': 'region', 'time_increment': 1, 'limit': 500,
          'fields': 'spend,inline_link_clicks', 'time_range': json.dumps({'since': ini, 'until': fim}), 'filtering': filt}, tentativas=5)
    print('estados x dia', len(geo))
except SystemExit:
    print('estados indisponíveis: usando o publicado')
    try:
        geo_pub = requests.get('https://planodevoo-dashboard.vercel.app/data.json', timeout=60).json().get('geo')
    except Exception as e:
        geo_pub = None; print('sem versão publicada', e)

subs = []; after = None
while True:
    p = {'limit': 50}
    if after: p['after'] = after
    r = requests.get('https://api.hubapi.com/form-integrations/v1/submissions/forms/' + CFG['form_hubspot'], headers=H, params=p, timeout=60)
    if r.status_code == 429: time.sleep(10); continue
    r.raise_for_status(); j = r.json()
    subs += j.get('results', []); after = j.get('paging', {}).get('next', {}).get('after')
    if not after: break
print('envios', len(subs))
json.dump({'ins': ins, 'ads': ads, 'anterior': anterior, 'geo': geo, 'geo_pub': None if geo is not None else geo_pub, 'subs': subs, 'coleta': dt.datetime.now(TZ).isoformat(timespec='minutes')}, open(os.path.join(RAW, 'raw.json'), 'w'))
