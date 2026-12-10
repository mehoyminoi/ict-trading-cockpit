"""Minimal official HTTP boundary; no SDK dependency, retries, redirects, or account discovery."""
import base64
import json
import os
from pathlib import Path
from urllib.parse import urlencode,urlsplit
from urllib.request import Request,build_opener,HTTPRedirectHandler
from urllib.error import HTTPError,URLError
from ict_cockpit.analysis.research_metadata import require,read_json

BASE='https://hist.databento.com/v0/'

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):raise ValueError('Provider redirect refused; review endpoint before retry')

class DatabentoHTTP:
    def __init__(self,key):
        require(isinstance(key,str) and key and '\n' not in key and '\r' not in key,'API key required locally')
        self._auth='Basic '+base64.b64encode((key+':').encode()).decode()
        self._opener=build_opener(NoRedirect())

    def _request(self,url,params=None,post=False):
        parsed=urlsplit(url)
        require(parsed.scheme=='https' and parsed.hostname in ('hist.databento.com','api.databento.com') and
                parsed.port in (None,443) and not parsed.username and not parsed.password and not parsed.fragment,
                'Untrusted provider URL')
        data=None
        if params is not None:
            encoded=urlencode({k:','.join(v) if isinstance(v,list) else str(v).lower() if isinstance(v,bool) else v for k,v in params.items() if v is not None})
            if post:data=encoded.encode()
            else:url+='?'+encoded
        request=Request(url,data=data,method='POST' if post else 'GET',headers={
            'Authorization':self._auth,'User-Agent':'ict-cockpit-acquisition/1',
            'Content-Type':'application/x-www-form-urlencoded'})
        try:return self._opener.open(request,timeout=30)
        except HTTPError as e:raise ValueError('Provider HTTP error '+str(e.code)+'; response body withheld') from None
        except (URLError,OSError):raise ValueError('Provider connection failed; no automatic retry') from None

    def _json(self,endpoint,params,post=False):
        with self._request(BASE+endpoint,params,post) as response:
            body=response.read(16_000_001);require(len(body)<=16_000_000,'Oversized provider JSON')
            return read_json(body)

    def ranges(self,dataset):return self._json('metadata.get_dataset_range',{'dataset':dataset})
    def cost(self,job):return self._json('metadata.get_cost',job,True)
    def submit(self,job):return self._json('batch.submit_job',job,True)
    def details(self,ident):return self._json('batch.get_job_details',{'job_id':ident})
    def files(self,ident):return self._json('batch.list_files',{'job_id':ident})

    def download(self,url,path,size):
        require(urlsplit(url).path.startswith('/v0/batch/download/'),'Unexpected download path')
        total=0
        with self._request(url) as response,Path(path).open('wb') as f:
            os.chmod(path,0o600)
            while True:
                b=response.read(min(1024*1024,size-total+1))
                if not b:break
                total+=len(b);require(total<=size,'Download exceeds listed size');f.write(b)
            f.flush();os.fsync(f.fileno())
        require(total==size,'Incomplete download; complete files retained')
