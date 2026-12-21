#!/usr/bin/env python3
"""CNFCPP observation. Public official GETs only; no update/deployment of mappings."""
import argparse, concurrent.futures, datetime, hashlib, html.parser, json, pathlib, re, ssl, sys, unicodedata
from urllib.request import Request, urlopen, build_opener, HTTPRedirectHandler
from urllib.parse import urlsplit, urlunsplit, urljoin, quote, unquote
ROOT="https://www.cnfcpp.tn"
ALLOWED_HOSTS={"www.cnfcpp.tn","cnfcpp.tn"}
LIMIT=15_000_000
PAGES=[ROOT+"/telecharger/",ROOT+"/credits-dimpot/",ROOT+"/droits-de-tirage/",ROOT+"/droit-de-tirage/"]
def now(): return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds").replace("+00:00","Z")
def sha(b): return hashlib.sha256(b).hexdigest()
def safe_url(url):
    p=urlsplit(url)
    if p.hostname not in ALLOWED_HOSTS or p.username or p.password or p.port not in (None,443,80):
        raise ValueError("Non-official URL")
    return urlunsplit(("https","www.cnfcpp.tn",quote(unquote(p.path),safe="/-._~"),p.query,""))
class SafeRedirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        return super().redirect_request(req,fp,code,msg,headers,safe_url(newurl))
def fetch(url):
    url=safe_url(url)
    req=Request(url,headers={"User-Agent":"DBS-Guide-CNFCPP-source-monitor/1.0","Cache-Control":"no-cache","Pragma":"no-cache"})
    with build_opener(SafeRedirect()).open(req,timeout=22) as r:
        if r.status!=200 or urlsplit(r.geturl()).hostname not in ALLOWED_HOSTS: raise IOError("Unexpected origin/status")
        data=r.read(LIMIT+1)
        if len(data)>LIMIT:raise IOError("Source too large")
        if not data:raise IOError("Empty source")
        return data
def norm(text):
    return re.sub(r"\s+"," ",unicodedata.normalize("NFKC",text)).strip()
class PageParser(html.parser.HTMLParser):
    def __init__(self,url):
        super().__init__(convert_charrefs=True); self.url=url; self.active=False; self.depth=0; self.skip=0; self.chunks=[]; self.links=[]; self.anchors=[]; self.found=False
    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs)
        if not self.active:
            if tag=="div" and "entry-content" in attrs.get("class","").split():
                self.active=True; self.depth=1; self.found=True
            return
        if tag in ("script","style","noscript"):self.skip+=1
        if tag=="div":self.depth+=1
        if tag=="a" and not self.skip and attrs.get("href"):
            try:
                url=safe_url(urljoin(self.url,attrs["href"]))
                self.links.append(url)
            except Exception:
                # External links still affect observation, but are never fetched.
                self.links.append(urljoin(self.url,attrs["href"]))
    def handle_endtag(self,tag):
        if not self.active:return
        if tag in ("script","style","noscript") and self.skip:self.skip-=1
        if tag=="div":
            self.depth-=1
            if self.depth==0:self.active=False
    def handle_data(self,data):
        if self.active and not self.skip:
            d=norm(data)
            if d:self.chunks.append(d)
def page_hash(url,raw):
    p=PageParser(url);p.feed(raw.decode("utf-8",errors="strict"));p.close()
    text=norm(" ".join(p.chunks))
    if not p.found or len(text)<500:raise IOError("Official content section not found or suspiciously short")
    # Includes all substantive links, preserving discovery of replacements/new rules/forms.
    obj={"text":text,"links":p.links}
    canonical=json.dumps(obj,ensure_ascii=False,separators=(",",":")).encode("utf-8")
    return sha(canonical),[u for u in p.links if urlsplit(u).hostname in ALLOWED_HOSTS and urlsplit(u).path.lower().endswith(".pdf")]
def binary_hash(url,raw,kind):
    if kind=="rule-pdf" and not raw.startswith(b"%PDF-"):raise IOError("Not a PDF")
    if kind=="form":
        ext=urlsplit(url).path.lower().rsplit(".",1)[-1]
        if ext in ("xlsx","docx") and not raw.startswith(b"PK\x03\x04"):raise IOError("Not an OOXML document")
        if ext in ("doc","xls") and not raw.startswith(bytes.fromhex("d0cf11e0a1b11ae1")):raise IOError("Not an OLE document")
    return sha(raw)
def probe(s):
    try:
        raw=fetch(s["url"]); digest=page_hash(s["url"],raw)[0] if s["kind"]=="page" else binary_hash(s["url"],raw,s["kind"])
        return dict(id=s["id"],kind=s["kind"],url=s["url"],expectedSha256=s["sha256"],observedSha256=digest,status="unchanged" if digest==s["sha256"] else "changed")
    except Exception as e:
        return dict(id=s["id"],kind=s["kind"],url=s["url"],expectedSha256=s["sha256"],observedSha256=None,status="unavailable",error=(type(e).__name__+": "+str(e))[:180])
def baseline(catalog):
    cat=json.loads(pathlib.Path(catalog).read_text(encoding="utf-8-sig"))
    forms=[]; rule_pdfs=set(); pages=[]
    for e in cat["entries"]:
        if e.get("legacySupplement") or e["id"] in ("CI.01G","FINC.01"):continue
        forms.append({"id":e["id"],"kind":"form","url":safe_url(e["resolvedUrl"]),"sha256":e["sha256"],"revision":e.get("revision")})
    for i,u in enumerate(PAGES):
        digest,links=page_hash(u,fetch(u)); rule_pdfs.update(links)
        pages.append({"id":"page-"+str(i+1),"kind":"page","url":u,"sha256":digest})
    rules=[]
    for i,u in enumerate(sorted(rule_pdfs)):
        digest=binary_hash(u,fetch(u),"rule-pdf")
        rules.append({"id":"legal-"+str(i+1),"kind":"rule-pdf","url":u,"sha256":digest})
    return {"schema":1,"baselineAt":now(),"scope":"CNFCPP official catalogue and four public procedure pages; linked official PDFs. Not a legal-compliance certification.","forms":forms,"rules":pages+rules}
def check(base):
    sources=base["forms"]+base["rules"]
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        results=list(pool.map(probe,sources))
    status="changed" if any(r["status"]=="changed" for r in results) else "unavailable" if any(r["status"]!="unchanged" for r in results) else "unchanged"
    return {"schema":1,"baselineAt":base["baselineAt"],"checkedAt":now(),"status":status,"scope":base["scope"],"sources":results}
def write(path,value):
    p=pathlib.Path(path);p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(value,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
def main():
    p=argparse.ArgumentParser();p.add_argument("--baseline",required=True);p.add_argument("--status",required=True);p.add_argument("--catalog");a=p.parse_args()
    if a.catalog:
        b=baseline(a.catalog);write(a.baseline,b)
    else:b=json.loads(pathlib.Path(a.baseline).read_text(encoding="utf-8-sig"))
    s=check(b);write(a.status,s)
    print(json.dumps({"status":s["status"],"checkedAt":s["checkedAt"],"forms":len(b["forms"]),"rules":len(b["rules"]),"issues":[x for x in s["sources"] if x["status"]!="unchanged"]},ensure_ascii=False))
if __name__=="__main__":main()

