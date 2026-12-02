"""극장은 그대로, 관객은 반토막 - 코로나 이후 한국 영화시장 침체 분석 대시보드
데이터: KOBIS 주간 박스오피스 TOP10(2016~), 영화진흥위원회 전국극장조사·영화산업 결산,
        질병관리청 확진환자 발생현황, 통계청 CPI, 방송통계포털 OTT 이용률
"""
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

st.set_page_config(page_title="극장은 그대로, 관객은 반토막", page_icon="🎬", layout="wide",
                   initial_sidebar_state="collapsed")

RED, PINK, LPINK, GRAY, DARK = "#FF2B3A", "#FF8D99", "#FFD0D5", "#8A8F98", "#2B2D33"
DATA = Path(__file__).parent / "data"

st.markdown("""
<style>
@import url('https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/static/pretendard.css');
html, body, [class*="css"], .stApp, button, input, textarea { font-family: 'Pretendard', sans-serif !important; }
[data-testid="stSidebar"], [data-testid="collapsedControl"] { display: none; }
.block-container { padding-top: 1.6rem; max-width: 1180px; }
h1 { font-weight: 800; letter-spacing: -0.02em; color: #2B2D33; }
.sub { color: #666; font-size: 1.02rem; margin: -0.4rem 0 1rem 0; }
.kpi { background: #FFF3F4; border-radius: 14px; padding: 14px 18px; }
.kpi b { display:block; font-size: 1.7rem; color: #FF2B3A; line-height: 1.2; }
.kpi span { font-size: .85rem; color: #555; }
.note { font-size: .82rem; color: #777; margin-top: -.3rem; }
.stTabs [data-baseweb="tab"] { font-weight: 700; font-size: 1.02rem; }
.stTabs [aria-selected="true"] { color: #FF2B3A !important; }
</style>
""", unsafe_allow_html=True)


@st.cache_data
def load():
    w = pd.read_csv(DATA / "weekly.csv", parse_dates=["date"]).set_index("date")
    y = pd.read_csv(DATA / "yearly.csv").set_index("year")
    h = pd.read_csv(DATA / "hikes.csv", parse_dates=["date"])
    return w, y, h


wk, yr, hikes = load()

# 변화점 탐지로 나눈 구간(주간 시장 매출의 평균 수준이 바뀐 곳)
SEGMENTS = [("2016-01-03", "2020-02-02", "코로나 이전"), ("2020-02-09", "2021-05-16", "직격"),
            ("2021-05-23", "2022-05-01", "회복 중"), ("2022-05-08", "2022-08-21", "반짝 회복"),
            ("2022-08-28", "2026-11-29", "정체")]
EVENTS = [("2020-02-09", "코로나19 확산"), ("2021-07-12", "수도권 4단계"), ("2022-04-18", "거리두기 전면 해제")]
CUT = pd.Timestamp("2022-04-18")

METRICS = {"시장 매출(억 원/주)": ("sales_eok", "억 원"), "관객 수(만 명/주)": ("aud_man", "만 명"),
           "평균 결제가(원)": ("price", "원")}


def base_layout(fig, height=430, title=None):
    fig.update_layout(height=height, margin=dict(l=10, r=10, t=50 if title else 20, b=10),
                      paper_bgcolor="white", plot_bgcolor="white",
                      font=dict(family="Pretendard, sans-serif", size=13, color=DARK),
                      legend=dict(orientation="h", y=1.1, x=0), title=dict(text=title, x=0, font=dict(size=16)))
    fig.update_xaxes(showgrid=False, linecolor="#DDD")
    fig.update_yaxes(gridcolor="#EEE", zeroline=False, tickformat=",")
    return fig


def vline(fig, x, label):
    fig.add_shape(type="line", x0=x, x1=x, y0=0, y1=1, yref="paper", line=dict(color=GRAY, width=1, dash="dot"))
    fig.add_annotation(x=x, y=1, yref="paper", text=label, showarrow=False, textangle=-90,
                       xanchor="right", yanchor="top", font=dict(size=11, color="#666"))


# ------------------------------------------------------------------ 머리글 + 입력 위젯
st.title("🎬 극장은 그대로, 관객은 반토막")
st.markdown('<div class="sub">코로나가 끝난 지 4년, 한국 영화관객은 왜 2019년의 절반일까? '
            '이변 시점을 찾고 가격·감염병·스크린 몰아주기·공급을 하나씩 확인합니다.</div>', unsafe_allow_html=True)

lo, hi = wk.index.min().date(), wk.index.max().date()
period = st.slider("분석 기간", min_value=lo, max_value=hi, value=(date(2019, 1, 1), hi), format="YYYY.MM")
sel = wk.loc[pd.Timestamp(period[0]):pd.Timestamp(period[1])]
if sel.empty:
    st.warning("선택한 기간에 데이터가 없습니다. 기간을 넓혀 주세요.")
    st.stop()

# 선택 기간 요약 숫자 (기간·지표를 바꾸면 함께 바뀝니다)
avg_sales = sel.sales_eok.mean()
vs = sel.vs2019.mean()
price = sel.price.mean()
covid_peak = sel.cases.max() if sel.cases.notna().any() else np.nan
k = st.columns(4)
k[0].markdown(f'<div class="kpi"><span>선택 기간 주평균 시장 매출</span><b>{avg_sales:,.0f}억 원</b></div>', unsafe_allow_html=True)
k[1].markdown(f'<div class="kpi"><span>2019년 같은 주 대비</span><b>{vs:,.0f}%</b></div>', unsafe_allow_html=True)
k[2].markdown(f'<div class="kpi"><span>TOP10 평균 결제가</span><b>{price:,.0f}원</b></div>', unsafe_allow_html=True)
k[3].markdown('<div class="kpi"><span>주간 확진자 최고치</span><b>' +
              (f"{covid_peak/1e4:,.0f}만 명" if covid_peak == covid_peak else "자료 없음") + '</b></div>',
              unsafe_allow_html=True)
st.write("")

tab1, tab2, tab3, tab4 = st.tabs(["① 이변: 언제 무너졌나", "② 가격은 얼마나 올랐나", "③ 감염병으로 설명되나", "④ 스크린·공급·OTT"])

# ------------------------------------------------------------------ ① 이변
with tab1:
    w1, w2 = st.columns([2, 1.4])
    with w1:
        metric_label = st.radio("지표", list(METRICS), horizontal=True, key="metric")
    with w2:
        mode = st.radio("값 표시", ["실제 값", "2019년 같은 주 대비 %"], horizontal=True, key="mode")
    col, unit = METRICS[metric_label]
    fig = go.Figure()
    if mode == "실제 값":
        yv = sel[col]
        ylab = metric_label
    else:
        b19 = wk[wk.index.year == 2019]
        b19 = b19.assign(woy=(b19.index.dayofyear - 1) // 7 + 1).set_index("woy")[col]
        woy = (sel.index.dayofyear - 1) // 7 + 1
        yv = pd.Series(sel[col].values / b19.reindex(woy).values * 100, index=sel.index)
        ylab = f"{metric_label} · 2019년 같은 주 = 100"
    fig.add_trace(go.Scatter(x=sel.index, y=yv, mode="lines", name=metric_label, line=dict(color=RED, width=2)))
    if mode == "실제 값" and col == "sales_eok":
        for a_, b_, name in SEGMENTS:
            sg = wk.loc[a_:b_, "sales_eok"]
            a0, b0 = max(pd.Timestamp(a_), sel.index.min()), min(pd.Timestamp(b_), sel.index.max())
            if a0 >= b0:
                continue
            fig.add_shape(type="line", x0=a0, x1=b0, y0=sg.mean(), y1=sg.mean(), line=dict(color=DARK, width=1.6, dash="dash"))
            fig.add_annotation(x=a0 + (b0 - a0) / 2, y=sg.mean(), text=f"{name} {sg.mean():,.0f}억", showarrow=False,
                               yshift=14, font=dict(size=11, color=DARK))
    if mode != "실제 값":
        fig.add_shape(type="line", x0=sel.index.min(), x1=sel.index.max(), y0=100, y1=100, line=dict(color=DARK, dash="dash", width=1))
    for d_, lab in EVENTS:
        if sel.index.min() <= pd.Timestamp(d_) <= sel.index.max():
            vline(fig, d_, lab)
    base_layout(fig, 460)
    fig.update_yaxes(title_text=ylab)
    st.plotly_chart(fig, use_container_width=True)

    seg = {n: wk.loc[a_:b_, "sales_eok"].mean() for a_, b_, n in SEGMENTS}
    st.markdown(
        f"**영화 매출은 두 번 크게 꺾였습니다.**\n\n"
        f"- **2020년 2월 (코로나 시작):** 주평균 매출이 {seg['코로나 이전']:,.0f}억 원에서 {seg['직격']:,.0f}억 원으로 급락했습니다.\n"
        f"- **2022년 8월 이후 (회복이 멈춤):** 2022년 5~8월에 {seg['반짝 회복']:,.0f}억 원까지 올랐다가 다시 내려와, "
        f"그 뒤로는 주평균 {seg['정체']:,.0f}억 원(코로나 이전의 {seg['정체']/seg['코로나 이전']*100:,.0f}%)에 머물러 있습니다.")
    st.markdown('<div class="note">시장 매출 = KOBIS 주간 TOP10 매출 ÷ TOP10 매출 점유율(영진위 공식 연간 통계와 3% 안팎으로 일치). '
                '점선과 숫자는 매출 수준이 바뀐 구간별 주평균입니다. 2026년은 11월 말까지입니다.</div>', unsafe_allow_html=True)

# ------------------------------------------------------------------ ② 가격
with tab2:
    pm = st.radio("가격 기준", ["명목(그때 가격)", "실질(물가 반영, 2020년 가격)"], horizontal=True, key="pm")
    left, right = st.columns(2)
    with left:
        ycol = "평균관람료" if pm.startswith("명목") else "실질관람료"
        yy = yr[ycol]
        fig = go.Figure(go.Bar(x=yy.index.astype(str), y=yy.values, marker_color=[RED if i in (2019, 2025) else PINK for i in yy.index],
                               text=[f"{v:,.0f}" for v in yy.values], textposition="outside"))
        base_layout(fig, 400, "연도별 평균 관람료(원)")
        fig.update_yaxes(range=[6000, yy.max() * 1.1])
        st.plotly_chart(fig, use_container_width=True)
    with right:
        s = sel.price.rolling(13, min_periods=4).mean()
        fig = go.Figure()
        ends = list(hikes.date) + [wk.index.max() + pd.Timedelta(days=7)]
        for i, r in hikes.iterrows():
            fig.add_trace(go.Scatter(x=[r.date, ends[i + 1]], y=[r.주말, r.주말], mode="lines", line=dict(color=RED, width=3),
                                     name="주말 정가", showlegend=i == 0))
            fig.add_trace(go.Scatter(x=[r.date, ends[i + 1]], y=[r.주중, r.주중], mode="lines", line=dict(color=PINK, width=3),
                                     name="주중 정가", showlegend=i == 0))
        fig.add_trace(go.Scatter(x=s.index, y=s.values, mode="lines", line=dict(color=DARK, width=2.4), name="실제 평균 결제가(13주 평균)"))
        fig.update_xaxes(range=[sel.index.min(), sel.index.max()])
        base_layout(fig, 400, "정가 vs 실제 결제가(원)")
        st.plotly_chart(fig, use_container_width=True)
    p19, p25 = yr.loc[2019], yr.loc[2025]
    st.markdown(
        f"**관람료는 올랐지만, 물가를 고려하면 2019년과 비슷합니다.**\n\n"
        f"- 평균 관람료는 2019년 {p19.평균관람료:,.0f}원에서 2025년 {p25.평균관람료:,.0f}원으로 {(p25.평균관람료/p19.평균관람료-1)*100:.0f}% 올랐습니다.\n"
        f"- 같은 기간 물가도 올랐기 때문에, 물가 상승분을 반영하면 변화는 {(p25.실질관람료/p19.실질관람료-1)*100:+.1f}%로 사실상 그대로입니다.\n"
        f"- 오른쪽 그래프처럼 정가는 여러 번 올랐지만, 실제로 낸 평균 금액은 정가보다 낮고 덜 올랐습니다.")
    st.markdown('<div class="note">정가: CGV 일반 2D 관람료 인상표(조사 자료). 실제 결제가: KOBIS TOP10 매출 ÷ 관객. '
                '연도별 평균: 영진위 결산 매출 ÷ 관객. 물가 반영: 통계청 소비자물가지수(2020년=100).</div>', unsafe_allow_html=True)

# ------------------------------------------------------------------ ③ 감염병
with tab3:
    DATA_START, DATA_END = pd.Timestamp("2020-01-26"), pd.Timestamp("2023-09-03")
    cases = sel.cases.where((sel.index >= DATA_START) & (sel.index <= DATA_END))   # 자료가 없는 주는 비워 둠
    vmax = float(np.nanmax(sel.vs2019.values)) if sel.vs2019.notna().any() else 100
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(go.Scatter(x=sel.index, y=cases.clip(lower=1), fill="tozeroy", name="주간 확진자(왼쪽)",
                             line=dict(color=PINK, width=1.2), fillcolor="rgba(255,141,153,.25)", connectgaps=False),
                  secondary_y=False)
    fig.add_trace(go.Scatter(x=sel.index, y=sel.vs2019, name="매출(오른쪽, 2019년 같은 주 = 100)", line=dict(color=RED, width=2.4)),
                  secondary_y=True)
    fig.update_yaxes(type="log", secondary_y=False, range=[2.5, 6.9], title_text="주간 확진자(명)",
                     tickvals=[1000, 10000, 100000, 1000000], ticktext=["1,000", "10,000", "100,000", "1,000,000"])
    fig.update_yaxes(secondary_y=True, range=[0, max(130, int(vmax * 1.12))], title_text="매출 (2019년 같은 주 = 100)", showgrid=False)
    x0, x1 = sel.index.min(), sel.index.max()
    for a_, b_, lab in [(x0, min(DATA_START, x1), "확진자 자료 없음(코로나 이전)"), (max(DATA_END, x0), x1, "확진자 자료 없음(2023.9 이후)")]:
        if a_ < b_:
            fig.add_shape(type="rect", x0=a_, x1=b_, y0=0, y1=1, yref="paper", fillcolor="rgba(0,0,0,.04)", line=dict(width=0), layer="below")
            fig.add_annotation(x=a_ + (b_ - a_) / 2, y=0.04, yref="paper", text=lab, showarrow=False, font=dict(size=11, color="#888"))
    if x0 <= CUT <= x1:
        vline(fig, CUT, "2022.4.18 거리두기 전면 해제")
    base_layout(fig, 560)
    fig.update_layout(margin=dict(l=10, r=10, t=70, b=10), legend=dict(orientation="h", y=1.14, x=0))
    st.plotly_chart(fig, use_container_width=True)

    WAVES = [("1차 확산 (2020.2~4)", "2020-02-16", "2020-04-12"), ("3차 확산 (2020.11~2021.1)", "2020-11-22", "2021-01-24"),
             ("4차 확산 (2021.7~9)", "2021-07-11", "2021-09-26"), ("오미크론 (2022.2~4)", "2022-02-20", "2022-04-17"),
             ("재확산 (2022.7~8)", "2022-07-17", "2022-08-28")]
    rows, raw = [], []
    for name, a_, b_ in WAVES:
        w_ = wk.loc[a_:b_]
        raw.append((w_.cases.mean(), w_.vs2019.median()))
        rows.append({"시기": name, "주평균 확진자(명)": f"{w_.cases.mean():,.0f}", "매출(2019년 같은 주 = 100)": f"{w_.vs2019.median():,.0f}"})
    st.markdown("**확진자가 많았던 시기별 매출**")
    st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
    lo_s, hi_s = min(r[1] for r in raw[:4]), max(r[1] for r in raw[:4])
    last_c, last_s = raw[-1]
    st.markdown(
        f"**감염병은 2020년 이후 매출이 급락하고 서서히 회복된 과정을 설명합니다.** 확진자가 늘어 거리두기가 강해지던 시기에는 매출이 2019년의 {lo_s:.0f}~{hi_s:.0f}% 수준까지 떨어졌습니다.\n\n"
        f"**그러나 거리두기가 풀린 뒤의 정체는 감염병으로 설명되지 않습니다.** 2022년 7~8월 재확산 때는 확진자가 주평균 약 {last_c/1e4:,.0f}만 명으로 "
        f"가장 많았는데도 매출은 2019년의 {last_s:.0f}% 수준까지 돌아왔습니다. "
        "그리고 거리두기가 없어지고 확진자가 줄어든 뒤에도 사람들은 극장을 예전만큼 찾지 않아, 매출은 2019년의 65% 선에서 더 오르지 않았습니다.")
    st.markdown('<div class="note">확진자: 질병관리청 확진환자 발생현황(2020.1~2023.9, 주 단위 합계). 회색 구간은 자료가 없는 기간입니다. '
                '그래프는 위에서 고른 분석 기간만큼 그려집니다.</div>', unsafe_allow_html=True)

# ------------------------------------------------------------------ ④ 스크린·공급·OTT
with tab4:
    y0, y1 = st.select_slider("연도 범위", options=list(yr.index), value=(2016, 2025), key="yr_rng")
    ys = yr.loc[y0:y1]
    r19, r25 = yr.loc[2019], yr.loc[2025]

    st.markdown("#### 스크린은 그대로인데, 스크린 하나당 관객은 절반으로")
    left, right = st.columns(2)
    with left:
        fig = make_subplots(specs=[[{"secondary_y": True}]])
        fig.add_trace(go.Bar(x=ys.index.astype(str), y=ys.스크린당관객만, name="스크린 1개당 연 관객(만 명)",
                             marker_color=[RED if i in (2019, 2025) else PINK for i in ys.index],
                             text=[f"{v:.1f}" for v in ys.스크린당관객만], textposition="outside"), secondary_y=False)
        fig.add_trace(go.Scatter(x=ys.index.astype(str), y=ys.스크린수, name="전국 스크린 수(개)", mode="lines+markers",
                                 line=dict(color=DARK, width=2)), secondary_y=True)
        fig.update_yaxes(range=[0, 11], secondary_y=False)
        fig.update_yaxes(range=[0, 4000], secondary_y=True, showgrid=False)
        base_layout(fig, 400, "스크린 수와 스크린당 관객")
        st.plotly_chart(fig, use_container_width=True)
    with right:
        t1 = wk[wk.index.year.isin(range(max(y0, 2016), min(y1, 2025) + 1))]
        g = t1.groupby(t1.index.year).agg(매출점유=("top1_share", "mean"), 스크린점유=("top1_scr_share", "mean"))
        fig = go.Figure()
        fig.add_trace(go.Bar(x=g.index.astype(str), y=g.매출점유, name="1위 영화의 매출 점유(%)", marker_color=PINK))
        fig.add_trace(go.Bar(x=g.index.astype(str), y=g.스크린점유, name="1위 영화의 스크린 점유(%)", marker_color=RED))
        fig.update_layout(barmode="group")
        base_layout(fig, 400, "1위 영화가 차지하는 비중")
        st.plotly_chart(fig, use_container_width=True)
    ratio = g.스크린점유 / g.매출점유
    st.markdown(
        f"- 전국 스크린 수는 2019년 {r19.스크린수:,.0f}개, 2025년 {r25.스크린수:,.0f}개로 거의 같습니다. "
        f"그런데 스크린 하나당 관객은 {r19.스크린당관객만:.1f}만 명에서 {r25.스크린당관객만:.1f}만 명으로 절반 아래로 줄었습니다. 극장이 줄어서가 아니라 관객이 줄어든 것입니다.\n"
        f"- 1위 영화는 매출 비중보다 스크린을 더 많이 가져갑니다. 그 정도(스크린 비중 ÷ 매출 비중)는 {ratio.index[0]}년 {ratio.iloc[0]:.2f}배에서 "
        f"{ratio.index[-1]}년 {ratio.iloc[-1]:.2f}배로 조금 커졌지만, 변화 폭은 크지 않습니다.")

    st.markdown("#### 영화 공급과 OTT")
    sup = st.radio("관객과 비교할 지표", ["개봉 편수", "100만 명 이상 본 영화 수"], horizontal=True, key="sup")
    scol = "개봉편수" if sup == "개봉 편수" else "100만이상편수"
    left, right = st.columns(2)
    with left:
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=ys.index.astype(str), y=ys.관객만 / r19.관객만 * 100, mode="lines+markers", name="관객 수",
                                 line=dict(color=RED, width=2.6)))
        fig.add_trace(go.Scatter(x=ys.index.astype(str), y=ys[scol] / r19[scol] * 100, mode="lines+markers", name=sup,
                                 line=dict(color=GRAY, width=2.6)))
        fig.add_shape(type="line", x0=0, x1=1, xref="paper", y0=100, y1=100, line=dict(color=DARK, dash="dot", width=1))
        base_layout(fig, 400, f"관객 수와 {sup} (2019년 = 100)")
        fig.update_yaxes(range=[0, 130])
        st.plotly_chart(fig, use_container_width=True)
    with right:
        fig = make_subplots(specs=[[{"secondary_y": True}]])
        fig.add_trace(go.Scatter(x=ys.index.astype(str), y=ys.OTT이용률, name="OTT 이용률(%, 왼쪽)", mode="lines+markers",
                                 line=dict(color=GRAY, width=2.6)), secondary_y=False)
        fig.add_trace(go.Scatter(x=ys.index.astype(str), y=ys.관객만 / r19.관객만 * 100, name="관객 수(2019년 = 100, 오른쪽)", mode="lines+markers",
                                 line=dict(color=RED, width=2.6)), secondary_y=True)
        fig.update_yaxes(range=[0, 100], secondary_y=False)
        fig.update_yaxes(range=[0, 125], secondary_y=True, showgrid=False)
        base_layout(fig, 400, "OTT 이용률과 관객 수")
        st.plotly_chart(fig, use_container_width=True)
    fo, lo_ = ys.OTT이용률.iloc[0], ys.OTT이용률.iloc[-1]
    st.markdown(
        f"- **공급:** 2025년 개봉 편수는 2019년보다 {abs(r25.개봉편수/r19.개봉편수-1)*100:.0f}% 적을 뿐인데({r19.개봉편수:,.0f}편 → {r25.개봉편수:,.0f}편), "
        f"관객은 {abs(r25.관객만/r19.관객만-1)*100:.0f}% 줄었습니다. 다만 100만 명 이상 본 영화는 {r19['100만이상편수']:.0f}편에서 {r25['100만이상편수']:.0f}편으로 줄었습니다. "
        "영화를 적게 만들어서가 아니라, 많이 보는 영화가 줄었다는 뜻입니다.\n"
        f"- **OTT:** 이용률은 {ys.index[0]}년 {fo:.0f}%에서 {ys.index[-1]}년 {lo_:.0f}%로 꾸준히 올랐습니다. 관객이 줄던 시기와 겹치지만, "
        "그것만으로 OTT 때문에 관객이 줄었다고 말할 수는 없습니다. 비교할 수 있는 연도가 10개뿐이고, 2019년에 이용률 조사 방식이 바뀌었기 때문입니다.")
    st.markdown('<div class="note">자료: 영화진흥위원회 전국극장조사·영화산업 결산, KOBIS, 방송통계포털 OTT 이용률. '
                '2026년은 연간 조사 전이라 제외했습니다.</div>', unsafe_allow_html=True)

st.divider()
st.caption("산업데이터시각화 개인 프로젝트 · 데이터: KOBIS, 영화진흥위원회, 질병관리청, 통계청, 방송통계포털 · "
           "AI 활용: Claude로 분석 코드·차트·대시보드 초안을 작성하고 결과 확인과 해석은 직접 검토")
