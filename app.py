import html
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from urllib.parse import quote
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import requests
import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(page_title="오늘 극장가", page_icon="🎟️", layout="wide", initial_sidebar_state="collapsed")

RED = "#FF2B3A"  # 쨍한 빨강
YEAR_COLOR = {2024: "#FFB4BC", 2025: "#FF7686", 2026: "#FF2B3A"}
SCALE = ["#FFD6DB", "#FF7686", "#FF2B3A"]
WEEK = ["월", "화", "수", "목", "금", "토", "일"]
MONTHS = [f"{m}월" for m in range(1, 13)]
YEARS = [2024, 2025, 2026]
SECTIONS = ["어제의 박스오피스", "연도별 비교", "흥행작 해부", "영화 파고들기"]
PRETENDARD = "https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css"

START = SECTIONS[3] if st.query_params.get("movie") else SECTIONS[0]
st.session_state.setdefault("nav", START)
NAV_I = SECTIONS.index(st.session_state["nav"]) if st.session_state["nav"] in SECTIONS else 0


def go_tab(name):
    st.session_state["nav"] = name


def open_movie(code):
    st.session_state["nav"] = SECTIONS[3]
    st.session_state["movie_sel"] = str(code)


st.markdown("""
<style>
@import url('""" + PRETENDARD + """');
:root{--pink:#FF2B3A;--hd-bg:#fff;--hd-fg:#292A32;--hd-sub:#7E7E87;--hd-line:#EDEDEF;--line:rgba(127,127,127,.28);--sf:rgba(127,127,127,.08)}
@media (prefers-color-scheme:dark){:root{--hd-bg:#141416;--hd-fg:#F2F2F3;--hd-line:#2D2D30}}
html,body,[class*="css"],.stApp,body *:not([data-testid="stIconMaterial"]){font-family:'Pretendard Variable',Pretendard,-apple-system,sans-serif !important}
#MainMenu,footer,[data-testid="stHeader"],[data-testid="stSidebar"],[data-testid="stSidebarCollapsedControl"]{display:none !important}
[data-testid="stMain"]{overflow-x:hidden}
.block-container{padding-top:0 !important;max-width:1200px}

.st-key-topnav{position:sticky;top:0;z-index:1000;background:var(--hd-bg);border-bottom:1px solid var(--hd-line);margin:0 calc(50% - 50vw) 6px;padding:0 calc(50vw - 50%)}
.brand{display:flex;align-items:center;gap:9px;font-size:21px;font-weight:800;letter-spacing:-.03em;color:var(--pink)}
.st-key-topnav{gap:0 !important}
.st-key-topnav [data-testid="stHorizontalBlock"]{align-items:center;gap:0}
.st-key-topnav [data-testid="stMarkdownContainer"] p{margin:0}
.brand{height:60px}
.st-key-topnav button{height:60px;padding:0 18px;background:transparent !important;border:0 !important;border-bottom:3px solid transparent !important;border-radius:0 !important;box-shadow:none !important}
.st-key-topnav button p{font-size:15px;font-weight:600;color:var(--hd-sub);white-space:nowrap}
.st-key-topnav button:hover p{color:var(--hd-fg)}
[class*="st-key-go_"]{display:none !important}
.tw{max-height:420px;overflow:auto;border:1px solid var(--line);border-radius:6px}
.tw table{border-collapse:collapse;width:100%;font-size:13px}
.tw th,.tw td{padding:8px 12px;border-bottom:1px solid var(--line);text-align:right;white-space:nowrap}
.tw th{position:sticky;top:0;background:var(--hd-bg);font-weight:700}

.h{font-size:22px;font-weight:700;letter-spacing:-.02em;margin:30px 0 2px}
.sub{opacity:.6;font-size:13px;margin-bottom:14px;line-height:1.55}
.yr{font-size:20px;font-weight:800;color:var(--pink);margin:6px 0 4px}
div[data-testid="stMetric"]{background:transparent;border:1px solid var(--line);border-radius:8px;padding:14px 18px}
[data-testid="stMetricValue"],[data-testid="stMetricValue"] *,[data-testid="stMetricLabel"] *{white-space:normal !important;overflow:visible !important;text-overflow:clip !important;overflow-wrap:anywhere}
[data-testid="stMetricValue"]{font-size:clamp(20px,2vw,26px) !important;font-weight:700 !important;line-height:1.25 !important}

.pv{border:1px solid var(--line);border-radius:6px;overflow:hidden}
.pv img,.ph{width:100%;aspect-ratio:2/3;object-fit:cover;display:block}
.ph{display:flex;align-items:center;justify-content:center;text-align:center;padding:14px;font-weight:700;font-size:16px;background:rgba(127,127,127,.18);box-sizing:border-box}
.pill{display:inline-block;margin:6px 0 14px;padding:9px 20px;border-radius:6px;background:var(--pink);color:#fff !important;font-weight:700;font-size:14px;text-decoration:none !important}
.pill:hover{opacity:.88}
.ft{margin-top:60px;padding:26px 0 30px;border-top:1px solid var(--line);font-size:12px;line-height:1.8;opacity:.6}
</style>
""" + f"<style>.st-key-nav_{NAV_I} button{{border-bottom-color:#FF2B3A !important}}.st-key-nav_{NAV_I} button p{{color:var(--hd-fg) !important;font-weight:800 !important}}</style>", unsafe_allow_html=True)


# ------------------------------------------------------------------
# 유틸
# ------------------------------------------------------------------
def secret(name):
    try:
        v = st.secrets[name]
    except Exception:
        v = os.getenv(name, "")
    return str(v).strip().strip('"').strip("'")


API_KEY = secret("KOBIS_API_KEY")
TMDB_KEY = secret("TMDB_API_KEY")


def esc(x):
    return html.escape(str(x))


def heading(title, desc=""):
    st.markdown(f'<div class="h">{title}</div><div class="sub">{desc}</div>', unsafe_allow_html=True)


def html_table(d):
    d = d.copy()
    for c in d.columns:
        if pd.api.types.is_float_dtype(d[c]):
            big = d[c].abs().max() > 1000
            d[c] = d[c].map(lambda v: "" if pd.isna(v) else (f"{v:,.0f}" if big else f"{v:,.1f}"))
    return '<div class="tw">' + d.to_html(index=False, border=0).replace("\n", "") + "</div>"


def style(fig, h=380, x=None, y=","):
    """차트 공통 스타일. 축 숫자는 M, K 대신 30,000 형태로 표시한다."""
    fig.update_layout(
        height=h, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=10, r=20, t=30, b=10), coloraxis_showscale=False, legend_title_text="",
        font=dict(family="Pretendard Variable, Pretendard, sans-serif"))
    fig.update_yaxes(tickformat=y, hoverformat=y)
    if x:
        fig.update_xaxes(tickformat=x, hoverformat=x)
    return fig


def pct(a, b):
    return f"{(a / b - 1) * 100:+,.1f}%" if b else None


# ------------------------------------------------------------------
# 포스터 (TMDB): 여러 편을 동시에 조회하고 서버 메모리에 보관
# ------------------------------------------------------------------
def _tmdb_call(path, key, **params):
    headers = {"accept": "application/json"}
    params = {"language": "ko-KR", **params}
    if key.startswith("eyJ"):
        headers["Authorization"] = f"Bearer {key}"
    else:
        params["api_key"] = key
    r = requests.get("https://api.themoviedb.org/3" + path, headers=headers, params=params, timeout=10)
    r.raise_for_status()
    return r.json()


@st.cache_resource
def _store():
    return {}


def _year_of(open_dt):
    y = str(open_dt)[:4]
    return y if y.isdigit() else ""


def _search_movie(title, year, key):
    attempts = [{"primary_release_year": year}] if year else []
    attempts.append({})
    t = title.replace(" ", "").casefold()
    fallback = {}
    for extra in attempts:
        found = _tmdb_call("/search/movie", key, query=title, include_adult="false", **extra).get("results", [])
        if not found:
            continue
        found.sort(key=lambda x: (not x.get("poster_path"),
                                  x.get("title", "").replace(" ", "").casefold() != t,
                                  -x.get("popularity", 0)))
        pp = found[0].get("poster_path")
        d = {"id": found[0]["id"], "poster": "https://image.tmdb.org/t/p/w500" + pp if pp else "",
             "rating": found[0].get("vote_average") or 0}
        if d["poster"]:
            return d
        fallback = fallback or d
    return fallback


def _lookup(args):
    title, year, key = args
    try:
        return (title, year), _search_movie(title, year, key), None
    except Exception as e:
        return (title, year), None, e


def prefetch_posters(items):
    if not TMDB_KEY:
        return
    store = _store()
    todo = list({(t, _year_of(o)) for t, o in items} - set(store))
    if not todo:
        return
    with ThreadPoolExecutor(max_workers=8) as pool:
        for k, res, err in pool.map(_lookup, [(t, y, TMDB_KEY) for t, y in todo]):
            if err:
                st.session_state["tmdb_err"] = str(err).replace(TMDB_KEY, "***")[:160]
            else:
                store[k] = res


def tmdb_match(title, open_dt=""):
    if not TMDB_KEY:
        return {}
    prefetch_posters([(title, open_dt)])
    return _store().get((title, _year_of(open_dt)), {})


def poster(title, open_dt=""):
    return tmdb_match(title, open_dt).get("poster", "")


# ------------------------------------------------------------------
# 가로 스크롤 카드 + 스크롤 위치에 따라 바뀌는 상세 수치
# ------------------------------------------------------------------
CAROUSEL = r"""<!doctype html><html><head><meta charset="utf-8"><style>
@import url('__FONT__');
:root{--pink:#FF2B3A;--fg:#292A32;--bg:#fff;--sub:#7E7E87;--line:rgba(127,127,127,.28);--sf:rgba(127,127,127,.08)}
*{box-sizing:border-box}
html,body{margin:0;background:transparent;color:var(--fg);font-family:'Pretendard Variable',Pretendard,-apple-system,sans-serif}
.wrap{position:relative}
.track{display:flex;gap:16px;overflow-x:hidden;scroll-behavior:smooth;padding:4px 2px 14px}
.cd{flex:none;width:160px;cursor:pointer;color:inherit;text-decoration:none}
.pw{position:relative;border-radius:6px;overflow:hidden;border:1px solid var(--line)}
.pw img,.ph{width:100%;aspect-ratio:2/3;object-fit:cover;display:block}
.ph{display:flex;align-items:center;justify-content:center;text-align:center;padding:12px;font-weight:700;background:rgba(127,127,127,.18)}
.pw:after{content:"";position:absolute;left:0;right:0;bottom:0;height:45%;background:linear-gradient(transparent,rgba(0,0,0,.55))}
.no{position:absolute;left:10px;bottom:4px;z-index:1;color:#fff;font-size:34px;font-weight:800;letter-spacing:-1px;line-height:1.1;text-shadow:0 1px 6px rgba(0,0,0,.4)}
.cd.on .pw{box-shadow:0 0 0 3px var(--pink)}
.cd h4{margin:10px 0 3px;font-size:15px;font-weight:700;line-height:1.35;word-break:keep-all;overflow-wrap:anywhere}
.cd.on h4{color:var(--pink)}
.cd p{margin:0;font-size:13px;line-height:1.5;color:var(--sub)}
.ar{position:absolute;top:84px;z-index:3;width:34px;height:56px;padding:0;border:0;background:none;cursor:pointer;filter:drop-shadow(0 1px 4px rgba(0,0,0,.7))}
.ar svg{width:34px;height:34px;display:block;margin:auto}
.ar.l{left:2px}.ar.r{right:2px}
.pn{display:none;border:1px solid var(--line);border-radius:10px;padding:18px 22px}
.pn.on{display:block}
.pn h3{margin:0 0 12px;font-size:18px;font-weight:700}
.pn h3 i{font-style:normal;color:var(--pink);margin-right:6px}
.sts{display:flex;flex-wrap:wrap;gap:12px 36px}
.sts b{display:block;font-size:20px;font-weight:700}
.sts span{font-size:12px;color:var(--sub)}
.go{display:inline-block;margin-top:14px;padding:8px 18px;border-radius:6px;background:var(--pink);color:#fff;font-size:13px;font-weight:700;text-decoration:none}
</style></head><body>
<div class="wrap"><button class="ar l" id="pv"><svg viewBox="0 0 24 24"><path d="M15 4L7 12L15 20" fill="none" stroke="#fff" stroke-width="3.6" stroke-linecap="round" stroke-linejoin="round"/></svg></button><button class="ar r" id="nx"><svg viewBox="0 0 24 24"><path d="M9 4L17 12L9 20" fill="none" stroke="#fff" stroke-width="3.6" stroke-linecap="round" stroke-linejoin="round"/></svg></button><div class="track" id="tr">__CARDS__</div></div>
<div>__PANELS__</div>
<script>
const tr=document.getElementById('tr'),cds=[...document.querySelectorAll('.cd')],pns=[...document.querySelectorAll('.pn')],pv=document.getElementById('pv'),nx=document.getElementById('nx');
let armed=-1;
function setOn(i){cds.forEach((c,k)=>c.classList.toggle('on',k===i));pns.forEach((p,k)=>p.classList.toggle('on',k===i));}
function cur(){const l=tr.getBoundingClientRect().left;let b=0,m=1e9;cds.forEach((c,k)=>{const d=Math.abs(c.getBoundingClientRect().left-l);if(d<m){m=d;b=k}});return b}
function edges(){pv.style.visibility=tr.scrollLeft>2?'visible':'hidden';nx.style.visibility=tr.scrollLeft<tr.scrollWidth-tr.clientWidth-2?'visible':'hidden';}
tr.addEventListener('scroll',()=>{armed=-1;setOn(cur());edges();});
function step(d){const n=Math.max(1,Math.floor(tr.clientWidth/176));tr.scrollBy({left:d*n*176});}
pv.onclick=()=>step(-1);nx.onclick=()=>step(1);
function go(code){try{const b=window.parent.document.querySelector('.st-key-go_'+code+' button');if(b)b.click();}catch(e){}}
document.querySelectorAll('.go').forEach(a=>a.addEventListener('click',e=>{e.preventDefault();go(a.dataset.c);}));
cds.forEach((c,i)=>c.addEventListener('click',e=>{e.preventDefault();if(armed===i){go(c.dataset.c);return;}armed=i;setOn(i);}));
function sync(){try{const d=window.parent.document,cs=getComputedStyle(d.querySelector('.stApp')||d.body),r=document.documentElement.style;r.setProperty('--fg',cs.color);r.setProperty('--bg',cs.backgroundColor);}catch(e){}}
sync();setInterval(sync,700);edges();
</script></body></html>"""


def carousel(items, height=570):
    cards, panels = [], []
    for i, it in enumerate(items):
        on = " on" if i == 0 else ""
        code = esc(it["code"])
        img = (f'<img src="{esc(it["poster"])}" alt="" loading="lazy">' if it["poster"]
               else f'<div class="ph">{esc(it["title"])}</div>')
        metas = "".join(f"<p>{esc(m)}</p>" for m in it.get("meta", []) if m)
        cards.append(f'<a class="cd{on}" data-c="{code}" href="?movie={code}"><div class="pw">{img}'
                     f'<span class="no">{it["rank"]}</span></div><h4>{esc(it["title"])}</h4>{metas}</a>')
        stats = "".join(f'<div><b>{esc(v)}</b><span>{esc(k)}</span></div>' for k, v in it["stats"])
        panels.append(f'<div class="pn{on}"><h3><i>{it["rank"]}위</i>{esc(it["title"])}</h3><div class="sts">{stats}</div>'
                      f'<a class="go" data-c="{code}" href="?movie={code}">영화 파고들기</a></div>')
    page = (CAROUSEL.replace("__FONT__", PRETENDARD)
            .replace("__CARDS__", "".join(cards)).replace("__PANELS__", "".join(panels)))
    try:
        components.html(page, height=height)
    except Exception:
        st.html(page)
    for it in items:  # 포스터 클릭을 받아 주는 숨은 버튼(화면에는 보이지 않음)
        st.button("이동", key=f"go_{it['code']}", on_click=open_movie, args=(it["code"],))


# ------------------------------------------------------------------
# 데이터
# ------------------------------------------------------------------
ENDPOINT = ("https://www.kobis.or.kr/kobisopenapi/"
            "webservice/rest/boxoffice/searchDailyBoxOfficeList.json")
TODAY = datetime.now(ZoneInfo("Asia/Seoul")).date()


def _clean(data):
    if data.empty:
        return data
    raw = data["date"].astype(str).str.replace(r"\D", "", regex=True).str[:8]
    data["date"] = pd.to_datetime(raw, format="%Y%m%d", errors="coerce")
    data = data.dropna(subset=["date"]).copy()
    for col in ["rank", "salesAmt", "salesShare", "audiCnt", "audiAcc", "scrnCnt", "showCnt"]:
        data[col] = pd.to_numeric(data[col], errors="coerce")
    data["연도"] = data["date"].dt.year
    data["월"] = data["date"].dt.month
    data["요일"] = data["date"].dt.dayofweek
    return data


def _fetch_day(key, d):
    try:
        r = requests.get(ENDPOINT, params={"key": key, "targetDt": d.strftime("%Y%m%d")}, timeout=15)
        r.raise_for_status()
        res = r.json().get("boxOfficeResult")
        if res is None:
            return d, None
        rows = res.get("dailyBoxOfficeList", [])
        for x in rows:
            x["date"] = d.strftime("%Y%m%d")
        return d, rows
    except Exception:
        return d, None


def _kobis_year(year, api_key):
    """CSV가 없는 연도는 KOBIS API로 하루씩 모으고, 받은 날짜는 파일에 저장해 다시 호출하지 않는다."""
    first = date(year, 1, 1)
    end = min(date(year, 12, 31), TODAY - timedelta(days=1))
    if not api_key or end < first:
        return pd.DataFrame()
    csv_p, done_p = f"kobis_cache_{year}.csv", f"kobis_done_{year}.txt"
    old = pd.read_csv(csv_p, dtype=str) if os.path.exists(csv_p) else pd.DataFrame()
    done = set(open(done_p).read().split()) if os.path.exists(done_p) else set()
    days = [first + timedelta(n) for n in range((end - first).days + 1)]
    todo = [d for d in days if d.strftime("%Y%m%d") not in done or d >= TODAY - timedelta(days=3)]
    new_rows, fresh = [], set()
    with ThreadPoolExecutor(max_workers=8) as pool:
        for d, rows in pool.map(lambda d: _fetch_day(api_key, d), todo):
            if rows is not None:
                fresh.add(d.strftime("%Y%m%d"))
                new_rows += rows
    done |= fresh
    if "date" in old:
        old = old[~old["date"].isin(fresh)]
    data = pd.concat([old, pd.DataFrame(new_rows)], ignore_index=True)
    try:
        data.to_csv(csv_p, index=False)
        open(done_p, "w").write(" ".join(sorted(done)))
    except Exception:
        pass
    return data


@st.cache_data(ttl=3600, show_spinner="박스오피스 데이터를 불러오는 중입니다. 처음에는 1분 정도 걸릴 수 있어요.")
def load_year(year, api_key):
    path = f"movie_data_{year}.csv"
    data = pd.read_csv(path) if os.path.exists(path) else _kobis_year(year, api_key)
    return _clean(data)


def load_all():
    frames = [f for f in (load_year(y, API_KEY) for y in YEARS) if not f.empty]
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


@st.cache_data(ttl=3600, show_spinner=False)
def get_latest_boxoffice(api_key):
    endpoint = ("https://www.kobis.or.kr/kobisopenapi/"
                "webservice/rest/boxoffice/searchDailyBoxOfficeList.json")
    today = datetime.now(ZoneInfo("Asia/Seoul")).date()
    errors = []
    for days_ago in range(1, 8):
        target_date = today - timedelta(days=days_ago)
        params = {"key": api_key, "targetDt": target_date.strftime("%Y%m%d")}
        try:
            response = requests.get(endpoint, params=params, timeout=15)
            response.raise_for_status()
            result = response.json()
            if "boxOfficeResult" not in result:
                errors.append(str(result)[:200])
                continue
            movies = result["boxOfficeResult"].get("dailyBoxOfficeList", [])
            if movies:
                live = pd.DataFrame(movies)
                for col in ["rank", "rankInten", "salesAmt", "salesShare", "audiCnt",
                            "audiAcc", "scrnCnt", "showCnt", "audiChange"]:
                    if col in live:
                        live[col] = pd.to_numeric(live[col], errors="coerce")
                return live, target_date.strftime("%Y-%m-%d")
        except Exception as e:
            errors.append(str(e))
    raise RuntimeError("최근 7일간 박스오피스 데이터를 확인하지 못했습니다. " + " / ".join(errors[-2:]))


# ------------------------------------------------------------------
# 화면 1: 어제의 박스오피스
# ------------------------------------------------------------------
def tab_today():
    heading("어제의 박스오피스", "포스터를 한 번 누르면 아래 수치가 그 영화의 것으로 바뀌고, 한 번 더 누르면 영화 파고들기로 이동합니다. 좌우 이동은 화살표 버튼으로 합니다.")
    if not API_KEY:
        st.warning("Streamlit Secrets에 KOBIS_API_KEY를 등록하면 최신 순위가 표시됩니다.")
        return
    try:
        with st.spinner("최신 순위를 불러오는 중입니다"):
            live, latest = get_latest_boxoffice(API_KEY)
    except Exception as e:
        st.warning(f"최신 박스오피스를 불러오지 못했습니다: {e}")
        return
    live = live.sort_values("rank").reset_index(drop=True)
    prefetch_posters(list(zip(live["movieNm"], live["openDt"])))
    ld = pd.to_datetime(latest)
    st.caption(f"집계 기준일 {ld.year}년 {ld.month}월 {ld.day}일")

    c1, c2, c3 = st.columns(3)
    c1.metric("10위권 하루 관객", f"{int(live['audiCnt'].sum()):,}명")
    c2.metric("10위권 하루 매출", f"{live['salesAmt'].sum() / 1e8:,.1f}억 원")
    c3.metric("1위의 관객 비중", f"{live.loc[0, 'audiCnt'] / live['audiCnt'].sum():.0%}")

    items = []
    for _, r in live.iterrows():
        try:
            days = f"{(ld - pd.to_datetime(r['openDt'])).days + 1:,}일째"
        except Exception:
            days = "알 수 없음"
        if str(r.get("rankOldAndNew")) == "NEW":
            mv = "신규 진입"
        elif r["rankInten"] > 0:
            mv = f"▲ {int(r['rankInten'])}계단"
        elif r["rankInten"] < 0:
            mv = f"▼ {abs(int(r['rankInten']))}계단"
        else:
            mv = "변동 없음"
        items.append(dict(
            rank=int(r["rank"]), title=r["movieNm"], poster=poster(r["movieNm"], r["openDt"]),
            code=str(r["movieCd"]),
            meta=[f"{str(r['openDt'])[:4]} · 하루 {int(r['audiCnt']):,}명"],
            stats=[("하루 관객", f"{int(r['audiCnt']):,}명"), ("누적 관객", f"{int(r['audiAcc']):,}명"),
                   ("스크린", f"{int(r['scrnCnt']):,}개"), ("개봉일차", f"개봉 {days}"),
                   ("개봉일", str(r["openDt"])), ("전일 대비", mv)]))
    carousel(items)

    heading("관객을 나눠 가진 모양", "면적이 클수록 하루 관객이 많습니다.")
    f = px.treemap(live, path=[px.Constant("10위권"), "movieNm"], values="audiCnt",
                   color="audiCnt", color_continuous_scale=SCALE)
    f.update_traces(texttemplate="<b>%{label}</b><br>%{value:,}명", marker_line_color="rgba(127,127,127,.4)")
    st.plotly_chart(style(f, 400))


# ------------------------------------------------------------------
# 화면 2: 연도별 비교
# ------------------------------------------------------------------
def tab_compare():
    heading("연도별 비교", "최근 3년의 한국 영화시장을 같은 잣대로 견줘 봅니다. 일별 박스오피스 10위 안에 든 영화만 집계합니다.")
    all_df = load_all()
    if all_df.empty:
        st.error("데이터를 불러오지 못했습니다. KOBIS_API_KEY 또는 movie_data CSV 파일을 확인해 주세요.")
        return
    last = all_df["date"].max()
    basis = st.radio("비교 기준", [f"같은 기간 (1월 1일 ~ {last.month}월 {last.day}일)", "각 연도 전체"], horizontal=True)
    d = all_df
    if basis.startswith("같은"):
        d = all_df[all_df["date"].dt.month * 100 + all_df["date"].dt.day <= last.month * 100 + last.day]
    years = sorted(int(y) for y in d["연도"].unique())
    cmap = {f"{y}년": YEAR_COLOR[y] for y in YEAR_COLOR}
    order = {"구분": [f"{y}년" for y in years]}

    agg = d.groupby("연도").agg(관객=("audiCnt", "sum"), 매출=("salesAmt", "sum"), 영화수=("movieCd", "nunique"))
    agg["티켓가"] = agg["매출"] / agg["관객"]
    agg["매출억"] = agg["매출"] / 1e8

    def bars(col, ttl, fmt):
        vals = [float(agg.loc[y, col]) for y in years]
        txt = [fmt(v) + (f"<br>{pct(v, vals[i - 1])}" if i else "") for i, v in enumerate(vals)]
        g = pd.DataFrame({"구분": [f"{y}년" for y in years], "값": vals, "라벨": txt})
        f = px.bar(g, x="구분", y="값", color="구분", color_discrete_map=cmap, text="라벨", title=ttl,
                   labels={"구분": "", "값": ""})
        f.update_traces(textposition="outside", cliponaxis=False)
        f.update_yaxes(range=[0, max(vals) * 1.3])
        style(f, 320)
        f.update_layout(showlegend=False, title_font_size=16, margin=dict(l=10, r=20, t=60, b=10))
        return f

    heading("연도별 핵심 지표", "막대 위의 퍼센트는 바로 앞 연도와 비교한 변화율입니다.")
    g1, g2 = st.columns(2)
    g1.plotly_chart(bars("관객", "관객 수(명)", lambda v: f"{v:,.0f}"))
    g2.plotly_chart(bars("매출억", "매출액(억 원)", lambda v: f"{v:,.0f}"))
    g3, g4 = st.columns(2)
    g3.plotly_chart(bars("티켓가", "평균 티켓 가격(원)", lambda v: f"{v:,.0f}"))
    g4.plotly_chart(bars("영화수", "10위권에 든 영화(편)", lambda v: f"{v:,.0f}"))

    mo = d.groupby(["연도", "월"], as_index=False).agg(관객=("audiCnt", "sum"), 매출=("salesAmt", "sum"))
    mo["월명"] = mo["월"].map(lambda m: f"{m}월")
    mo["구분"] = mo["연도"].map(lambda y: f"{y}년")
    mo["티켓가"] = mo["매출"] / mo["관객"]
    heading("월별 관객", "달마다 극장을 찾은 관객 수를 연도별로 겹쳐 봅니다.")
    f = px.line(mo, x="월명", y="관객", color="구분", markers=True, color_discrete_map=cmap,
                category_orders={**order, "월명": MONTHS}, labels={"월명": "", "관객": "관객 수(명)"})
    f.update_traces(line_width=3, marker_size=8)
    st.plotly_chart(style(f, 380))

    a, b = st.columns(2)
    with a:
        heading("요일별 하루 평균 관객", "")
        day = d.groupby(["연도", "date"], as_index=False)["audiCnt"].sum()
        day["요일명"] = day["date"].dt.dayofweek.map(lambda i: WEEK[i])
        wk = day.groupby(["연도", "요일명"], as_index=False)["audiCnt"].mean()
        wk["구분"] = wk["연도"].map(lambda y: f"{y}년")
        f = px.bar(wk, x="요일명", y="audiCnt", color="구분", barmode="group", color_discrete_map=cmap,
                   category_orders={**order, "요일명": WEEK}, labels={"요일명": "", "audiCnt": "관객 수(명)"})
        st.plotly_chart(style(f, 340))
    with b:
        heading("월별 평균 티켓 가격", "")
        f = px.line(mo, x="월명", y="티켓가", color="구분", markers=True, color_discrete_map=cmap,
                    category_orders={**order, "월명": MONTHS}, labels={"월명": "", "티켓가": "원"})
        f.update_traces(line_width=3, marker_size=8)
        st.plotly_chart(style(f, 340))

    mv = d.groupby(["연도", "movieCd", "movieNm"], as_index=False)["audiCnt"].sum()
    conc = []
    for y, g in mv.groupby("연도"):
        g = g.sort_values("audiCnt", ascending=False)
        conc.append({"구분": f"{int(y)}년", "비중": g.head(3)["audiCnt"].sum() / g["audiCnt"].sum() * 100})
    heading("흥행 쏠림", "그해 관객 가운데 상위 3편이 가져간 몫입니다. 높을수록 소수의 영화에 관객이 몰렸다는 뜻입니다.")
    f = px.bar(pd.DataFrame(conc), x="구분", y="비중", color="구분", color_discrete_map=cmap,
               category_orders=order, labels={"구분": "", "비중": "상위 3편 비중(%)"}, text="비중")
    f.update_traces(texttemplate="%{y:.1f}%", textposition="outside")
    f.update_layout(showlegend=False)
    st.plotly_chart(style(f, 320, y=".0f"))

    heading("해마다 가장 많이 본 영화 5편", "")
    for c, y in zip(st.columns(len(years)), years):
        t = mv[mv["연도"] == y].nlargest(5, "audiCnt").sort_values("audiCnt")
        f = px.bar(t, x="audiCnt", y="movieNm", orientation="h", color_discrete_sequence=[YEAR_COLOR[y]],
                   labels={"audiCnt": "관객 수(명)", "movieNm": ""}, title=f"{y}년")
        f.update_layout(showlegend=False)
        c.plotly_chart(style(f, 320, x=",", y=None))


# ------------------------------------------------------------------
# 화면 3: 흥행작 해부
# ------------------------------------------------------------------
def tab_hits():
    heading("흥행작 해부", "기간을 고르고 그 사이 가장 많이 본 영화와 상영 기회의 관계를 살펴봅니다.")
    c1, c2 = st.columns([1, 3])
    year = c1.selectbox("연도", YEARS[::-1], format_func=lambda y: f"{y}년" + (" (어제까지)" if y == TODAY.year else ""))
    df = load_year(year, API_KEY)
    if df.empty:
        st.error(f"{year}년 데이터를 불러오지 못했습니다. KOBIS_API_KEY 또는 movie_data_{year}.csv 파일을 확인해 주세요.")
        return
    months = sorted(int(m) for m in df["월"].dropna().unique())
    if len(months) > 1:
        m_from, m_to = c2.select_slider("기간 (월)", options=months, value=(months[0], months[-1]),
                                        format_func=lambda x: f"{x}월", key=f"m_{year}")
    else:
        m_from = m_to = months[0]
    filtered = df[df["월"].between(m_from, m_to)]
    if filtered.empty:
        st.info("선택한 기간에 데이터가 없습니다.")
        return
    st.caption(f"{year}년 {m_from}월 ~ {m_to}월, 일별 10위 안에 든 영화 {filtered['movieCd'].nunique()}편 기준")

    ms = (filtered.groupby(["movieCd", "movieNm"], as_index=False)
          .agg(개봉일=("openDt", "first"), 관객수=("audiCnt", "sum"), 매출액=("salesAmt", "sum"),
               상영횟수=("showCnt", "sum"), 평균스크린수=("scrnCnt", "mean"), TOP10일수=("date", "nunique"),
               최고순위=("rank", "min")))
    ms["회당관객"] = ms["관객수"] / ms["상영횟수"].replace(0, np.nan)
    ranked = ms.sort_values("관객수", ascending=False).reset_index(drop=True)
    top10 = ranked.head(10)
    prefetch_posters(list(zip(top10["movieNm"], top10["개봉일"])))

    heading("기간 내 흥행 TOP 10", f"상위 3편이 이 기간 관객의 {ranked['관객수'].head(3).sum() / ranked['관객수'].sum():.0%}를 차지했습니다.")
    items = []
    for i, (_, r) in enumerate(top10.iterrows()):
        items.append(dict(
            rank=i + 1, title=r["movieNm"], poster=poster(r["movieNm"], r["개봉일"]), code=str(r["movieCd"]),
            meta=[f"{str(r['개봉일'])[:4]} · 누적 {int(r['관객수']):,}명"],
            stats=[("누적 관객", f"{int(r['관객수']):,}명"), ("매출액", f"{r['매출액'] / 1e8:,.1f}억 원"),
                   ("상영 횟수", f"{int(r['상영횟수']):,}회"), ("평균 스크린", f"{r['평균스크린수']:,.0f}개"),
                   ("10위권 일수", f"{int(r['TOP10일수'])}일"), ("개봉일", str(r["개봉일"]))]))
    carousel(items)

    heading("상영 기회와 관객", "점 하나가 영화 한 편이고, 점이 클수록 스크린이 많았습니다. 점선은 상영 횟수에 따른 관객 수의 추세(회귀선)입니다.")
    sc = ranked.dropna(subset=["상영횟수", "관객수"]).copy()
    if len(sc) >= 3:
        x = sc["상영횟수"].astype(float).to_numpy()
        y = sc["관객수"].astype(float).to_numpy()
        slope, icpt = np.polyfit(x, y, 1)
        ss = ((y - y.mean()) ** 2).sum()
        r2 = 1 - ((y - (slope * x + icpt)) ** 2).sum() / ss if ss else 0.0
        sc["이름"] = [n if i < 8 else "" for i, n in enumerate(sc["movieNm"])]
        f = px.scatter(sc, x="상영횟수", y="관객수", size="평균스크린수", text="이름", hover_name="movieNm",
                       color_discrete_sequence=["#FF8D99"], opacity=0.75,
                       hover_data={"이름": False, "상영횟수": ":,", "관객수": ":,", "평균스크린수": ":,.0f"},
                       labels={"상영횟수": "누적 상영 횟수(회)", "관객수": "누적 관객 수(명)"})
        xs = np.array([x.min(), x.max()])
        f.add_trace(go.Scatter(x=xs, y=slope * xs + icpt, mode="lines", line=dict(color=RED, width=3, dash="dash"),
                               hoverinfo="skip", name="회귀선"))
        f.update_traces(textposition="top center")
        f.update_layout(showlegend=False)
        st.plotly_chart(style(f, 480, x=","))
        k1, k2, k3 = st.columns(3)
        k1.metric("상영 1회가 늘 때 관객 증가", f"{slope:+,.1f}명")
        k2.metric("설명력(결정계수 R²)", f"{r2:.2f}")
        k3.metric("분석 영화", f"{len(sc):,}편")
        st.caption(f"이 기간에는 상영 횟수가 1회 늘어날 때마다 관객 수가 평균 {slope:,.1f}명 더 많은 경향이 있습니다. "
                   "다만 상영 기회가 관객을 만든 것인지, 관객이 많은 영화에 상영관이 더 배정된 것인지는 이 분석만으로 구분할 수 없습니다.")
        with st.expander("결정계수(R²)가 뭔가요?"):
            st.markdown(
                "<p><b>점들이 점선(회귀선) 가까이에 얼마나 모여 있는지</b>를 0부터 1 사이 숫자로 나타낸 값입니다.</p>"
                "<ul><li>1에 가까울수록: 상영 횟수만 알아도 관객 수를 꽤 잘 짐작할 수 있습니다.</li>"
                "<li>0에 가까울수록: 상영 횟수가 비슷해도 관객 수가 제각각이라, 상영 횟수로는 관객 수를 짐작하기 어렵습니다.</li></ul>"
                f"<p>이번 값은 <b>{r2:.2f}</b>입니다. 영화들 사이의 관객 수 차이 가운데 약 <b>{r2 * 100:.0f}%</b>는 상영 횟수로 설명되고, "
                f"나머지 약 {100 - r2 * 100:.0f}%는 작품 평판, 입소문, 개봉 시기 같은 다른 요인 때문이라는 뜻입니다.</p>",
                unsafe_allow_html=True)
    else:
        st.info("회귀선을 그리려면 영화가 3편 이상 필요합니다.")

    heading("한 회차를 가장 알차게 채운 영화", "TOP 10 가운데 상영 1회당 관객이 많은 순서입니다.")
    f = px.bar(top10.sort_values("회당관객"), x="회당관객", y="movieNm", orientation="h",
               color="회당관객", color_continuous_scale=SCALE, labels={"회당관객": "상영 1회당 관객(명)", "movieNm": ""})
    st.plotly_chart(style(f, 400, x=",", y=None))

    with st.expander("전체 영화 표와 CSV 내려받기"):
        detail = ranked.rename(columns={"movieCd": "영화 코드", "movieNm": "영화명"})
        st.markdown(html_table(detail), unsafe_allow_html=True)
        st.download_button("CSV 내려받기", detail.to_csv(index=False, encoding="utf-8-sig"),
                           file_name=f"movie_analysis_{year}.csv", mime="text/csv")


# ------------------------------------------------------------------
# 화면 4: 영화 파고들기
# ------------------------------------------------------------------
def movie_numbers(sub, per_row=3):
    acc = sub["audiAcc"].max()
    acc = acc if pd.notna(acc) else sub["audiCnt"].sum()
    items = [("누적 관객", f"{int(acc):,}명"), ("하루 최다 관객", f"{int(sub['audiCnt'].max()):,}명"),
             ("최고 순위", f"{int(sub['rank'].min())}위"), ("10위권 일수", f"{sub['date'].nunique()}일"),
             ("개봉일", str(sub["openDt"].iloc[0]))]
    for i in range(0, len(items), per_row):
        for c, (k, v) in zip(st.columns(per_row), items[i:i + per_row]):
            c.metric(k, v)


def tab_find():
    heading("영화 파고들기", "최근 3년 기록 안에서 영화 한 편의 박스오피스 흐름을 따라갑니다.")
    d = load_all()
    if d.empty:
        st.error("데이터를 불러오지 못했습니다. KOBIS_API_KEY 또는 movie_data CSV 파일을 확인해 주세요.")
        return
    ex = (d.groupby("movieCd", as_index=False)
          .agg(movieNm=("movieNm", "first"), 개봉일=("openDt", "first"), 관객수=("audiCnt", "sum"))
          .sort_values("관객수", ascending=False))
    ex["movieCd"] = ex["movieCd"].astype(str)
    names = dict(zip(ex["movieCd"], ex["movieNm"]))
    codes = list(names)
    want = str(st.query_params.get("movie", ""))
    if st.session_state.get("movie_sel") not in codes:
        st.session_state["movie_sel"] = want if want in codes else codes[0]
    code = st.selectbox("영화 선택", codes, key="movie_sel", format_func=lambda c: names[c])
    row = ex[ex["movieCd"] == code].iloc[0]
    sub = d[d["movieCd"].astype(str) == code].sort_values("date")
    info = tmdb_match(row["movieNm"], row["개봉일"])
    purl = info.get("poster", "")
    img = f'<img src="{esc(purl)}" alt="">' if purl else f'<div class="ph">{esc(row["movieNm"])}</div>'
    tmdb_url = (f"https://www.themoviedb.org/movie/{info['id']}" if info.get("id")
                else f"https://www.themoviedb.org/search?query={quote(row['movieNm'])}")
    label = "TMDB에서 이 영화 보기" if info.get("id") else "TMDB에서 검색하기"

    l, r = st.columns([1, 3])
    with l:
        st.markdown(f'<div class="pv">{img}</div>', unsafe_allow_html=True)
    with r:
        st.markdown(f'<div class="h" style="margin-top:0;font-size:30px">{esc(row["movieNm"])}</div>'
                    f'<a class="pill" href="{esc(tmdb_url)}" target="_blank" rel="noopener">{label}</a>',
                    unsafe_allow_html=True)
        movie_numbers(sub)

    heading("하루 관객", "10위 안에 든 날의 관객 수입니다.")
    f = px.area(sub, x="date", y="audiCnt", labels={"date": "", "audiCnt": "하루 관객(명)"})
    f.update_traces(line_color=RED, fillcolor="rgba(255,43,58,.16)")
    style(f, 280)
    f.update_xaxes(tickformat="%-m월 %-d일", hoverformat="%Y년 %-m월 %-d일")
    st.plotly_chart(f)

    heading("순위 궤적", "위로 갈수록 높은 순위입니다.")
    f = go.Figure(go.Scatter(x=sub["date"], y=sub["rank"], mode="lines+markers",
                             line=dict(color=RED, width=3, shape="hv"), marker=dict(size=7, color=RED),
                             hovertemplate="%{x|%-m월 %-d일} %{y}위<extra></extra>"))
    f.update_yaxes(range=[10.5, 0.5], dtick=1)
    style(f, 280, y=None)
    f.update_xaxes(tickformat="%-m월 %-d일")
    st.plotly_chart(f)


# ------------------------------------------------------------------
# 상단 고정 내비게이션
# ------------------------------------------------------------------
with st.container(key="topnav"):
    cols = st.columns([1.5, 1.45, 1, 1, 1.45, 2.2], vertical_alignment="center")
    cols[0].markdown('<div class="brand">🎬 오늘 극장가</div>', unsafe_allow_html=True)
    for i, name in enumerate(SECTIONS):
        cols[i + 1].button(name, key=f"nav_{i}", on_click=go_tab, args=(name,))

nav = st.session_state["nav"]
{SECTIONS[0]: tab_today, SECTIONS[1]: tab_compare, SECTIONS[2]: tab_hits, SECTIONS[3]: tab_find}[nav]()

st.markdown(
    '<div class="ft"><b>데이터 출처</b><br>박스오피스 영화진흥위원회 KOBIS 일별 박스오피스, 포스터와 평점 TMDB<br>'
    '연도별 분석은 일별 10위권 영화에 한정됩니다.<br>'
    'This product uses the TMDB API but is not endorsed or certified by TMDB.</div>', unsafe_allow_html=True)
if st.session_state.get("tmdb_err"):
    st.caption(f"포스터 불러오기 오류: {st.session_state['tmdb_err']}")
