
import streamlit as st
import requests, re, time, os, html
from urllib.parse import urlparse, urljoin
from datetime import datetime, timezone
import pandas as pd
from io import BytesIO

st.set_page_config(page_title="LeadHunter V6", page_icon="🛰️", layout="wide")
st.markdown("""
<style>
.stApp{background:radial-gradient(ellipse at top,#122c47 0%,#07111e 48%,#030711 100%);color:#eaf6ff}
[data-testid="stMetric"]{background:#0b1e31;border:1px solid #2bdcff55;padding:14px;border-radius:14px}
div.stButton>button{border:1px solid #2bdcff;background:linear-gradient(90deg,#0b4264,#102d4b);color:#eafaff;border-radius:10px}
.monitor{background:#04101d;border:1px solid #22d8ff77;border-radius:12px;padding:12px;font-family:monospace}
.pulse{display:inline-block;width:9px;height:9px;background:#31ffb4;border-radius:50%;box-shadow:0 0 14px #31ffb4;animation:p 1s infinite}
@keyframes p{50%{opacity:.3;transform:scale(.7)}}
</style>
""",unsafe_allow_html=True)

st.title("🛰️ LEADHUNTER V6")
st.caption("Business + e-commerce public-contact research | Supabase persistent vault")

def secret(name, default=""):
    try: return st.secrets.get(name, default)
    except Exception: return os.getenv(name,default)

SUPABASE_URL=secret("SUPABASE_URL").rstrip("/")
SUPABASE_KEY=secret("SUPABASE_SERVICE_ROLE_KEY")
ADMIN_PASSWORD=secret("LEADHUNTER_ADMIN_PASSWORD")
if not SUPABASE_URL or not SUPABASE_KEY:
    st.error("Supabase credentials are not configured. Follow README Setup before launching.")
    st.stop()
if ADMIN_PASSWORD:
    pw=st.sidebar.text_input("Dashboard access password",type="password")
    if pw != ADMIN_PASSWORD:
        st.info("Enter the dashboard password to continue.")
        st.stop()

BASE=SUPABASE_URL+"/rest/v1/leads"
HEAD={"apikey":SUPABASE_KEY,"Authorization":"Bearer "+SUPABASE_KEY,"Content-Type":"application/json","Prefer":"resolution=merge-duplicates,return=representation"}
UA={"User-Agent":"LeadHunterPublicBusinessResearch/1.0"}
EMAIL_RE=re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b",re.I)
PAYPAL=[re.compile(x,re.I) for x in [r"paypal\.com/(?:checkout|buttons|cgi-bin/webscr)",r"paypalobjects\.com",r"paypal-button|paypalcheckout",r"www\.paypal\.com/sdk/js"]]
STOP=False

def log_event(msg,level="INFO"):
    try:
        requests.post(SUPABASE_URL+"/rest/v1/events",headers={**HEAD,"Prefer":"return=minimal"},
          json={"event_at":datetime.now(timezone.utc).isoformat(),"level":level,"message":str(msg)[:900]},timeout=15)
    except: pass

def get_rows():
    r=requests.get(BASE,headers={**HEAD,"Prefer":"return=representation"},params={"select":"*","order":"created_at.desc","limit":"1000"},timeout=20)
    r.raise_for_status(); return r.json()

def upsert(row):
    r=requests.post(BASE,headers={**HEAD,"Prefer":"resolution=merge-duplicates,return=representation"},json=row,params={"on_conflict":"website"},timeout=25)
    r.raise_for_status()

def delete_all():
    r=requests.delete(BASE,headers={**HEAD,"Prefer":"return=minimal"},params={"id":"not.is.null"},timeout=25)
    r.raise_for_status()

def norm_url(u):
    u=u.strip()
    if not u:return None
    if not u.startswith(("http://","https://")):u="https://"+u
    p=urlparse(u)
    if not p.netloc or "." not in p.netloc:return None
    return p.scheme+"://"+p.netloc

def get_html(url):
    try:
        r=requests.get(url,headers=UA,timeout=12,allow_redirects=True)
        if r.status_code>=400 or "text/html" not in r.headers.get("content-type","").lower():return None,r.url
        return r.text[:1_000_000],r.url
    except:return None,url

def provider(email):
    d=email.split("@")[-1].lower()
    m={"gmail.com":"Gmail","googlemail.com":"Gmail","outlook.com":"Outlook","hotmail.com":"Hotmail","live.com":"Outlook","icloud.com":"iCloud","me.com":"iCloud","yahoo.com":"Yahoo","proton.me":"Proton","protonmail.com":"Proton"}
    return m.get(d,"Business/custom")

def research(url,category,country,source):
    url=norm_url(url)
    if not url:return False
    h,final=get_html(url)
    if not h:log_event("Fetch failed/skipped "+url,"WARN");return False
    title=re.search(r"<title[^>]*>(.*?)</title>",h,re.I|re.S)
    name=re.sub(r"\s+"," ",re.sub("<[^>]+>","",title.group(1))).strip() if title else urlparse(final).netloc
    emails=set(x.lower().strip(".,;:!?()[]{}<>") for x in EMAIL_RE.findall(h))
    evidence=[final]
    host=urlparse(final).netloc
    links=[]
    for href in re.findall(r'href=["\']([^"\']+)["\']',h,re.I):
        u=urljoin(final,href); p=urlparse(u)
        if p.netloc==host and any(k in p.path.lower() for k in ["contact","about","impressum"]) and p.scheme in ["http","https"]:
            links.append(u)
    for u in list(dict.fromkeys(links))[:2]:
        hh,_=get_html(u)
        if hh: emails.update(x.lower() for x in EMAIL_RE.findall(hh)); evidence.append(u)
        time.sleep(.8)
    emails={e for e in emails if len(e)<254 and not any(x in e for x in ["example.com","test.com","domain.com"])}
    pp="No public PayPal marker"; strength="None"
    if any(p.search(h) for p in PAYPAL):pp="Public PayPal integration marker detected";strength="Medium"
    elif re.search(r"\bpaypal\b",h,re.I):pp="PayPal mention, integration unconfirmed";strength="Low"
    email=sorted(emails)[0] if emails else ""
    row={"business_name":html.unescape(name[:180]),"website":final,"category":category,"country":country,
         "email":email,"email_provider":provider(email) if email else "",
         "paypal_signal":pp,"signal_strength":strength,"source":source,
         "evidence_url":evidence[0],"notes":f"{len(emails)} public contact address(es) detected",
         "created_at":datetime.now(timezone.utc).isoformat()}
    upsert(row);log_event(f"Stored/reconciled {name}; public email {'found' if email else 'not found'}; PayPal evidence {strength}")
    return True

def auto_discover(area,shop_tags,limit):
    # Restrained public OpenStreetMap discovery, only business records carrying website tags.
    qtags=[]
    for tag in shop_tags:
        tag=tag.replace('"','')
        qtags += [f'node["shop"="{tag}"]["website"](area.a);',f'way["shop"="{tag}"]["website"](area.a);']
    query='[out:json][timeout:25];area["name"="'+area.replace('"','')+'"]->.a;('+"".join(qtags)+');out center '+str(min(limit,50))+';'
    try:
        r=requests.post("https://overpass-api.de/api/interpreter",data=query,headers=UA,timeout=35);r.raise_for_status()
        out=[]
        for el in r.json().get("elements",[]):
            t=el.get("tags",{});u=norm_url(t.get("website",""))
            if u:out.append((t.get("name") or urlparse(u).netloc,u))
        return list(dict.fromkeys(out))[:limit]
    except Exception as e:
        log_event("Auto discovery failed: "+str(e),"ERROR");return []

# Topline
try:
    rows=get_rows()
except Exception as e:
    st.error(f"Supabase connection/table error: {e}")
    st.stop()
df=pd.DataFrame(rows)
m1,m2,m3,m4=st.columns(4)
m1.metric("Persistent leads",len(df))
m2.metric("Public contact emails",int((df.email.fillna("")!="").sum()) if len(df) else 0)
m3.metric("PayPal public signals",int(df.paypal_signal.fillna("").str.contains("detected|mention",case=False).sum()) if len(df) else 0)
m4.metric("Cloud vault","CONNECTED")
st.markdown('<div class="monitor"><span class="pulse"></span> LIVE CONTROL CORE · SUPABASE REST · PUBLIC BUSINESS SOURCES · BOUNDED REQUESTS</div>',unsafe_allow_html=True)

with st.sidebar:
    st.header("Target profile")
    mode=st.radio("Add target websites",["Auto","Manually Target"],help="Auto discovers bounded public business listings in a chosen area. Manual researches the websites you enter.")
    categories=st.multiselect("Business verticals",["Business","E-commerce","Retail","Services","Technology","Hospitality"],["Business","E-commerce"])
    country=st.text_input("Country / region","Worldwide")
    providers=st.multiselect("Email provider filter",["Gmail","Outlook","Hotmail","iCloud","Yahoo","Proton","Business/custom"],["Gmail","Outlook","Hotmail","iCloud","Yahoo","Proton","Business/custom"])
    only_pp=st.checkbox("Filter to public PayPal marker")
    st.caption("Provider is inferred from the visible email domain. Workspace/custom-domain hosting is often indeterminate.")

tabs=st.tabs(["CONTROL CENTER","LEAD VAULT & EXPORT","EVENT MONITOR","ADMIN"])
with tabs[0]:
    if mode=="Manually Target":
        raw=st.text_area("Website targets, one per line",height=170,placeholder="https://merchant.example\nhttps://company.example")
        if st.button("▶ START MANUAL RESEARCH",use_container_width=True):
            urls=[x.strip() for x in raw.splitlines() if x.strip()]
            bar=st.progress(0); status=st.empty()
            for i,u in enumerate(urls):
                status.write("Researching "+u)
                try: research(u,(categories or ["Business"])[0],country,"Manual target")
                except Exception as e:log_event("Manual target error "+str(e),"ERROR")
                bar.progress((i+1)/max(1,len(urls)));time.sleep(1.1)
            st.success("Manual batch complete. Reload to view latest rows.")
    else:
        st.subheader("Auto discovery")
        st.warning("Auto mode is deliberately bounded to public business directory records in a selected area. It is not an unrestricted internet-wide email harvester.")
        area=st.text_input("Area / city / region to search in OpenStreetMap","Dhaka")
        tags=st.multiselect("Business listing types",["clothes","electronics","computer","beauty","shoes","books","gift","sports","supermarket","department_store"],["clothes","electronics","beauty"])
        max_sites=st.slider("Maximum websites this run",5,50,20,5)
        if st.button("▶ START AUTO DISCOVERY",use_container_width=True):
            STOP=False
            candidates=auto_discover(area,tags,max_sites)
            st.write(f"Discovered {len(candidates)} listings with public website fields.")
            bar=st.progress(0);status=st.empty()
            for i,(nm,u) in enumerate(candidates):
                status.write(f"Processing {i+1}/{len(candidates)} · {nm} · {u}")
                try:research(u,(categories or ["Business"])[0],country,"OpenStreetMap public business listing")
                except Exception as e:log_event("Auto research error "+str(e),"ERROR")
                bar.progress((i+1)/max(1,len(candidates)));time.sleep(1.2)
            st.success("Auto batch completed.")
    st.info("STOP behavior: each run is a bounded foreground batch. Use Streamlit's stop/rerun control to interrupt; no hidden background process is started.")

with tabs[1]:
    try: rows=get_rows(); vault=pd.DataFrame(rows)
    except Exception as e:st.error(str(e));vault=pd.DataFrame()
    if len(vault):
        filt=vault[vault.email_provider.isin(providers)] if providers and "email_provider" in vault else vault
        if only_pp:filt=filt[filt.paypal_signal.str.contains("detected|mention",case=False,na=False)]
        st.dataframe(filt,hide_index=True,use_container_width=True)
        st.download_button("Export CSV",filt.to_csv(index=False).encode(),"leadhunter_v6.csv","text/csv")
        b=BytesIO()
        with pd.ExcelWriter(b,engine="openpyxl") as w:filt.to_excel(w,index=False,sheet_name="Leads")
        st.download_button("Export Excel XLSX",b.getvalue(),"leadhunter_v6.xlsx","application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        emails="\n".join(sorted(set(x for x in filt.email.fillna("").astype(str) if x.strip())))
        st.download_button("Export TXT one email per line",emails,"leadhunter_emails.txt","text/plain")
    else:st.info("No leads in the cloud vault yet.")
with tabs[2]:
    try:
        ev=requests.get(SUPABASE_URL+"/rest/v1/events",headers=HEAD,params={"select":"*","order":"event_at.desc","limit":"100"},timeout=15).json()
        ed=pd.DataFrame(ev)
        if len(ed):
            st.markdown('<div class="monitor"><span class="pulse"></span> EVENT STREAM · RECENT 100</div>',unsafe_allow_html=True)
            st.dataframe(ed,hide_index=True,use_container_width=True)
        else:st.write("No events recorded.")
    except Exception as e:st.warning("Event table is not configured or accessible: "+str(e))
    if st.button("Refresh events"):st.rerun()
with tabs[3]:
    st.subheader("Destructive action")
    st.warning("Permanent cloud database deletion. Protect this dashboard with a strong access password.")
    confirm=st.checkbox("I confirm deleting every LeadHunter lead record")
    if st.button("DELETE ALL CLOUD LEADS",disabled=not confirm):
        try:delete_all();log_event("All leads deleted by authorized dashboard operator","WARN");st.success("Lead table cleared.");st.rerun()
        except Exception as e:st.error(str(e))
st.caption("This app records public business contact data only. No account validation, private PayPal user identification, login probing, or access-control bypass.")
