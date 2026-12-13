"""Read only public product endpoints. Never persist user reviews or identifiers."""
import concurrent.futures as cf
import datetime as dt
import hashlib
import json
import re
import time
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from xml.etree import ElementTree

APP = '6767745877'
BUNDLE = 'dev.bluesky.tidy'
CHANNEL = 'UCsxVdzN8rcCrHQCdrvjuAkQ'
SHORT = 'r-eObJGHHns'
LANDING = 'https://stevelin001.github.io/tidy-gallery-legal-pages/try/'
MARKETS = ['us', 'gb', 'ca', 'au', 'jp', 'tw', 'hk', 'de', 'fr', 'sg']

def get(url):
    for attempt in range(2):
        try:
            req = Request(url, headers={'User-Agent':'TidyGallery-PublicCheck/1.0','Accept':'*/*'})
            with urlopen(req, timeout=12) as res:
                if res.status!=200 or res.url.split('/')[2]!=url.split('/')[2]:
                    raise ValueError('endpoint')
                data=res.read(1500001)
                if len(data)>1500000:
                    raise ValueError('size')
                return data
        except Exception:
            if attempt: raise
            time.sleep(2)

def landing():
    h=get(LANDING).decode()
    return {'store':bool(re.search(r'href="https://apps\.apple\.com/us/app/[^"]+/id'+APP+'"',h)),
            'contact':'mailto:support@aitip.app' in h,
            'form':'feishu.cn/share/base/' in h,
            'demo':'src="./sort.mp4"' in h}

def product():
    data=json.loads(get('https://itunes.apple.com/lookup?id='+APP+'&country=us'))['results']
    record=next(x for x in data if x.get('bundleId')==BUNDLE and str(x.get('trackId'))==APP)
    version=record['version']
    if not re.fullmatch(r'[0-9.]{1,20}',version): raise ValueError('version')
    return {'version':version,'rating_count':record.get('userRatingCount')}

def video():
    data=json.loads(get('https://www.youtube.com/oembed?url=https%3A%2F%2Fwww.youtube.com%2Fwatch%3Fv%3D'+SHORT+'&format=json'))
    return {'author_match':data.get('author_name')=='Tidy Gallery','video_match':SHORT in data.get('thumbnail_url','')}

def feed():
    xml=get('https://www.youtube.com/feeds/videos.xml?channel_id='+CHANNEL)
    if b'<!DOCTYPE' in xml.upper(): raise ValueError('unexpected document type')
    doc=ElementTree.fromstring(xml)
    # YouTube sometimes omits UC on the feed while retaining it on entries.
    root_id=doc.findtext('{*}channelId')
    author=doc.findtext('{*}author/{*}uri')
    canonical='https://www.youtube.com/channel/'+CHANNEL
    if root_id not in (CHANNEL,CHANNEL[2:]) or (author and author.rstrip('/')!=canonical):
        raise ValueError('channel')
    if root_id!=CHANNEL and not author:
        raise ValueError('unverified channel')
    rows=[]
    for item in doc.findall('{*}entry')[:10]:
        vid=item.findtext('{*}videoId','')
        if item.findtext('{*}channelId')!=CHANNEL or not re.fullmatch(r'[a-zA-Z0-9_-]{11}',vid):
            raise ValueError('entry mismatch')
        stat=item.find('.//{*}statistics')
        count=stat.get('views') if stat is not None else None
        if count is not None and not re.fullmatch(r'[0-9]{1,18}',count):
            raise ValueError('invalid views')
        rows.append({'id':vid,'views':int(count) if count is not None else None})
    return rows

def failure(exc):
    # Keep a reason code only. Never expose remote error bodies, paths or headers.
    if isinstance(exc,HTTPError): return 'http_'+str(exc.code)
    if isinstance(exc,TimeoutError): return 'timeout'
    if isinstance(exc,URLError): return 'network'
    if isinstance(exc,ElementTree.ParseError): return 'xml_parse'
    if isinstance(exc,ValueError) and str(exc) in ('channel','unverified channel','entry mismatch','invalid views'):
        return str(exc).replace(' ','_')
    return 'invalid_response'

def reviews(country):
    url='https://itunes.apple.com/'+country+'/rss/customerreviews/id='+APP+'/sortby=mostrecent/json'
    data=json.loads(get(url))['feed']
    if '/'+country+'/rss/customerreviews/id='+APP+'/' not in data['id']['label']: raise ValueError('product')
    records=data.get('entry',[])
    # A changed fingerprint signals an updated public feed, not a new unique customer.
    signatures=[]
    for rec in records:
        if 'im:rating' not in rec: continue
        signatures.append((rec['id']['label'],rec['updated']['label'],int(rec['im:rating']['label'])))
    return {'rows':len(signatures),'low':sum(x[2]<=2 for x in signatures),
            'signature':hashlib.sha256(json.dumps(sorted(signatures)).encode()).hexdigest()[:16]}

def check():
    tasks={'trial':landing,'apple_us':product,'youtube_oembed':video,'youtube_feed':feed}
    tasks.update({code:(lambda code=code:reviews(code)) for code in MARKETS})
    with cf.ThreadPoolExecutor(3) as pool:
        results={name:pool.submit(fn) for name,fn in tasks.items()}
        data={k:(None if f.exception() else f.result()) for k,f in results.items()}
        data['errors']={k:failure(f.exception()) for k,f in results.items() if f.exception()}
    data['youtube_short_id']=SHORT
    row=next((r for r in data['youtube_feed'] or [] if r['id']==SHORT),None)
    data['youtube_short_views']=row['views'] if row else None
    data['youtube_short_status']=data['errors'].get('youtube_feed') or (
        'video_not_listed' if not row else 'views_missing' if row['views'] is None else 'ok')
    data['instagram_reel_status']='not_connected'
    data['youtube_poll_status']='not_connected'
    data['checked_utc']=dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    data['public_app_id']=APP
    data['review_markets_checked']=sum(data[c] is not None for c in MARKETS)
    data['version']=(data['apple_us'] or {}).get('version','unknown')
    data['trial_links']='ok' if data['trial'] and all(data['trial'].values()) else 'check'
    data['review_snapshot']=' '.join(c+':'+data[c]['signature'] for c in MARKETS if data[c] and data[c]['rows']) or 'none'
    data['recent_low_rows']=sum(data[c]['low'] for c in MARKETS if data[c])
    return data

if __name__=='__main__':
    print(json.dumps(check(),sort_keys=True,separators=(',',':')))
