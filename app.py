"""DISCORD RELEASE ONLY
SOURCE: https://discord.gg/w2dBXypy7T
QUESTIONS: @neptune.laicey / @Blaznn
DO NOT REUPLOAD, RESELL, OR CLAIM AS YOUR OWN
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import yfinance as yf


st.set_page_config(
    page_title="Options Expected Move | discord.gg/w2dBXypy7T",
    page_icon="📈",
    layout="wide",
)


@dataclass(frozen=True)
class ExpectedMovePoint:
    label: str
    target_days: int
    expiry: date
    days_to_expiry: int
    atm_strike: float
    call_mid: float
    put_mid: float
    expected_move: float
    upper: float
    lower: float


HORIZONS: tuple[tuple[str, int], ...] = (
    ("Daily", 1),
    ("Weekly", 7),
    ("Monthly", 30),
)

INSIDE_RANGE_PROBABILITY = 0.6827
ONE_SIGMA_TAIL_PROBABILITY = 0.1587
TWO_SIGMA_TAIL_PROBABILITY = 0.0228


def _price_from_row(row: pd.Series) -> float:
    bid = float(row.get("bid", 0.0) or 0.0)
    ask = float(row.get("ask", 0.0) or 0.0)
    last = float(row.get("lastPrice", 0.0) or 0.0)

    if bid > 0 and ask > 0:
        return (bid + ask) / 2.0
    if last > 0:
        return last
    if ask > 0:
        return ask
    return bid


def _select_expiry(expiries: list[date], target_days: int, today: date) -> date:
    future = [(expiry - today).days for expiry in expiries]
    eligible = [expiry for expiry, days in zip(expiries, future, strict=True) if days >= target_days]
    if eligible:
        return min(eligible, key=lambda expiry: (expiry - today).days)
    return max(expiries)


def _nearest_atm_pair(calls: pd.DataFrame, puts: pd.DataFrame, spot_price: float) -> tuple[pd.Series, pd.Series]:
    common_strikes = sorted(set(calls["strike"]).intersection(set(puts["strike"])))
    if not common_strikes:
        raise ValueError("No common strikes found between calls and puts.")

    atm_strike = min(common_strikes, key=lambda strike: abs(float(strike) - spot_price))
    call_row = calls.loc[calls["strike"] == atm_strike].iloc[0]
    put_row = puts.loc[puts["strike"] == atm_strike].iloc[0]
    return call_row, put_row


@st.cache_data(ttl=300, show_spinner=False)
def fetch_price_history(ticker: str, period: str) -> pd.DataFrame:
    history = yf.Ticker(ticker).history(period=period, interval="1d", auto_adjust=False)
    if history.empty:
        raise ValueError(f"No price history found for {ticker}.")
    return history.reset_index()


@st.cache_data(ttl=300, show_spinner=False)
def fetch_expected_moves(ticker: str) -> tuple[float, list[ExpectedMovePoint]]:
    yf_ticker = yf.Ticker(ticker)
    history = yf_ticker.history(period="5d", interval="1d", auto_adjust=False)
    if history.empty:
        raise ValueError(f"No recent price data found for {ticker}.")

    spot_price = float(history["Close"].iloc[-1])
    raw_expiries = list(yf_ticker.options)
    if not raw_expiries:
        raise ValueError(f"No listed option expiries found for {ticker}.")

    expiries = [datetime.strptime(expiry_str, "%Y-%m-%d").date() for expiry_str in raw_expiries]
    today = datetime.now().date()
    points: list[ExpectedMovePoint] = []

    for label, target_days in HORIZONS:
        expiry = _select_expiry(expiries, target_days, today)
        chain = yf_ticker.option_chain(expiry.strftime("%Y-%m-%d"))
        call_row, put_row = _nearest_atm_pair(chain.calls, chain.puts, spot_price)
        call_mid = _price_from_row(call_row)
        put_mid = _price_from_row(put_row)
        expected_move = call_mid + put_mid

        points.append(
            ExpectedMovePoint(
                label=label,
                target_days=target_days,
                expiry=expiry,
                days_to_expiry=max((expiry - today).days, 0),
                atm_strike=float(call_row["strike"]),
                call_mid=call_mid,
                put_mid=put_mid,
                expected_move=expected_move,
                upper=spot_price + expected_move,
                lower=spot_price - expected_move,
            )
        )

    return spot_price, points


def build_projection_chart(history: pd.DataFrame, spot_price: float, points: list[ExpectedMovePoint]) -> go.Figure:
    history = history.copy()
    history["Date"] = pd.to_datetime(history["Date"]).dt.tz_localize(None)
    last_date = history["Date"].iloc[-1]
    daily_point, weekly_point, monthly_point = points
    milestone_dates = [
        pd.Timestamp(last_date),
        pd.Timestamp(daily_point.expiry),
        pd.Timestamp(weekly_point.expiry),
        pd.Timestamp(monthly_point.expiry),
    ]

    fig = go.Figure()

    fig.add_trace(
        go.Scatter(
            x=history["Date"],
            y=history["Close"],
            mode="lines",
            name="Price",
            line=dict(color="#111111", width=3),
            hoverinfo="skip",
        )
    )

    fig.add_trace(
        go.Scatter(
            x=[last_date],
            y=[spot_price],
            mode="markers",
            name="Current price",
            marker=dict(size=14, color="#111111", line=dict(color="white", width=2)),
            hovertemplate="Current price<br>$%{y:.2f}<extra></extra>",
            showlegend=False,
        )
    )

    band_series = {
        "+2 sigma": [
            spot_price,
            spot_price + 2 * daily_point.expected_move,
            spot_price + 2 * weekly_point.expected_move,
            spot_price + 2 * monthly_point.expected_move,
        ],
        "+1 sigma": [spot_price, daily_point.upper, weekly_point.upper, monthly_point.upper],
        "Spot": [spot_price, spot_price, spot_price, spot_price],
        "-1 sigma": [spot_price, daily_point.lower, weekly_point.lower, monthly_point.lower],
        "-2 sigma": [
            spot_price,
            spot_price - 2 * daily_point.expected_move,
            spot_price - 2 * weekly_point.expected_move,
            spot_price - 2 * monthly_point.expected_move,
        ],
    }
    band_order = ["+2 sigma", "+1 sigma", "Spot", "-1 sigma", "-2 sigma"]
    marker_band_order = ["+2 sigma", "+1 sigma", "-1 sigma", "-2 sigma"]

    for label in band_order:
        if label == "Spot":
            continue
        width = 1.4 if label == "Spot" else 2.5
        dash = "solid" if label == "Spot" else "dash"
        color = "rgba(75,85,99,0.55)" if label == "Spot" else "#222222"
        fig.add_trace(
            go.Scatter(
                x=milestone_dates,
                y=band_series[label],
                mode="lines",
                name=label,
                line=dict(color=color, width=width, dash=dash, shape="spline", smoothing=1.1),
                hoverinfo="skip",
                showlegend=False,
            )
        )

    def add_horizon_markers(horizon_label: str, milestone_index: int, point_ref: ExpectedMovePoint) -> None:
        levels = [band_series[label][milestone_index] for label in marker_band_order]
        fig.add_trace(
            go.Scatter(
                x=[milestone_dates[milestone_index]] * len(levels),
                y=levels,
                mode="markers",
                name=f"{horizon_label} markers",
                marker=dict(size=11, color="#8b1e1e", line=dict(color="white", width=1.8)),
                customdata=[
                    [
                        horizon_label,
                        label,
                        point_ref.expiry.strftime("%b %d, %Y"),
                        point_ref.days_to_expiry,
                        abs(level - spot_price),
                    ]
                    for label, level in zip(marker_band_order, levels, strict=True)
                ],
                hovertemplate=(
                    "%{customdata[0]} horizon<br>"
                    "Band: %{customdata[1]}<br>"
                    "Expiry: %{customdata[2]}<br>"
                    "Days out: %{customdata[3]}<br>"
                    "Projected move: $%{customdata[4]:.2f}<br>"
                    "Level: $%{y:.2f}<extra></extra>"
                ),
                showlegend=False,
            )
        )

    add_horizon_markers("D", 1, daily_point)
    add_horizon_markers("W", 2, weekly_point)
    add_horizon_markers("M", 3, monthly_point)

    all_levels = [level for values in band_series.values() for level in values]
    y_min = min(all_levels)
    y_max = max(all_levels)
    y_span = max(y_max - y_min, 1.0)
    bottom_label_y = y_min - y_span * 0.12

    for x_value, label in zip(milestone_dates[1:], ["D", "W", "M"], strict=True):
        fig.add_annotation(
            x=x_value,
            y=bottom_label_y,
            text=label,
            showarrow=False,
            font=dict(size=16, color="#8b1e1e"),
            yanchor="top",
        )

    right_x = milestone_dates[-1]
    x_offset = 44
    probability_labels = [
        (
            band_series["+2 sigma"][-1] + (band_series["+2 sigma"][-1] - band_series["+1 sigma"][-1]) * 0.22,
            f"{TWO_SIGMA_TAIL_PROBABILITY * 100:.1f}%",
            16,
            "#444444",
        ),
        (
            (band_series["+2 sigma"][-1] + band_series["+1 sigma"][-1]) / 2.0,
            f"{ONE_SIGMA_TAIL_PROBABILITY * 100:.1f}%",
            16,
            "#444444",
        ),
        (
            (band_series["+1 sigma"][-1] + band_series["-1 sigma"][-1]) / 2.0,
            f"{INSIDE_RANGE_PROBABILITY * 100:.1f}%",
            18,
            "#111111",
        ),
        (
            (band_series["-1 sigma"][-1] + band_series["-2 sigma"][-1]) / 2.0,
            f"{ONE_SIGMA_TAIL_PROBABILITY * 100:.1f}%",
            16,
            "#444444",
        ),
        (
            band_series["-2 sigma"][-1] - (band_series["-1 sigma"][-1] - band_series["-2 sigma"][-1]) * 0.22,
            f"{TWO_SIGMA_TAIL_PROBABILITY * 100:.1f}%",
            16,
            "#444444",
        ),
    ]
    for y_value, text, font_size, color in probability_labels:
        fig.add_annotation(
            x=right_x,
            y=y_value,
            text=text,
            showarrow=False,
            font=dict(size=font_size, color=color),
            xanchor="left",
            xshift=x_offset,
        )

    fig.update_layout(
        height=680,
        margin=dict(l=10, r=10, t=30, b=20),
        paper_bgcolor="white",
        plot_bgcolor="white",
        showlegend=False,
        hovermode="closest",
        dragmode=False,
        xaxis=dict(
            title="",
            showgrid=False,
            zeroline=False,
            tickformat="%b %d",
            fixedrange=True,
        ),
        yaxis=dict(
            title="",
            showgrid=False,
            zeroline=False,
            tickprefix="$",
            fixedrange=True,
            range=[bottom_label_y - y_span * 0.02, y_max + y_span * 0.08],
        ),
    )

    return fig


def render_summary_cards(spot_price: float, points: list[ExpectedMovePoint]) -> None:
    cols = st.columns(len(points) + 1)
    cols[0].metric("Spot", f"${spot_price:,.2f}")
    for idx, point in enumerate(points, start=1):
        cols[idx].metric(
            f"{point.label} EM",
            f"${point.expected_move:,.2f}",
            f"{point.days_to_expiry}d to {point.expiry.strftime('%b %d')}",
        )


def render_details(points: list[ExpectedMovePoint]) -> None:
    frame = pd.DataFrame(
        [
            {
                "Horizon": point.label,
                "Expiry": point.expiry.strftime("%Y-%m-%d"),
                "Days to Expiry": point.days_to_expiry,
                "ATM Strike": round(point.atm_strike, 2),
                "Call Mid": round(point.call_mid, 2),
                "Put Mid": round(point.put_mid, 2),
                "Expected Move": round(point.expected_move, 2),
                "Upper": round(point.upper, 2),
                "Lower": round(point.lower, 2),
            }
            for point in points
        ]
    )
    st.dataframe(frame, use_container_width=True, hide_index=True)


def main() -> None:
    st.title("Options Expected Move")
    st.caption("Daily, weekly, and monthly expected move using Yahoo Finance options data and the ATM straddle midpoint.")

    with st.sidebar:
        st.header("Inputs")
        ticker = st.text_input("Ticker", value="SPY").strip().upper()
        history_period = st.selectbox("Price history", options=["1mo", "3mo", "6mo", "1y"], index=1)
        refresh = st.button("Refresh")

    if not ticker:
        st.info("Enter a ticker to begin.")
        return

    if refresh:
        st.cache_data.clear()

    try:
        history = fetch_price_history(ticker, history_period)
        spot_price, points = fetch_expected_moves(ticker)
    except Exception as exc:  # noqa: BLE001
        st.error(f"Could not load data for {ticker}: {exc}")
        return

    render_summary_cards(spot_price, points)
    st.plotly_chart(
        build_projection_chart(history, spot_price, points),
        use_container_width=True,
        config={
            "displayModeBar": False,
            "scrollZoom": False,
            "doubleClick": False,
        },
    )

    st.markdown(
        """
        **What expected move means**

        Expected move is the options market's estimate of how far a stock could move by a certain date.
        It does **not** predict direction. It just gives you a likely range.
        """
    )

    st.subheader("Expected Move Details")
    render_details(points)

    st.markdown(
        """
        **How this is calculated**

        - Finds the at-the-money strike for the selected ticker.
        - Pulls the call and put for the chosen expiries from Yahoo Finance.
        - Uses the option midpoint when possible, otherwise falls back to last price.
        - Expected move = ATM call midpoint + ATM put midpoint.
        - Daily, weekly, and monthly horizons are matched to the nearest listed expiries around 1, 7, and 30 days.
        - This is the **ATM straddle price method**. It is a practical options estimate, not exchange-official probability math.
        - If you loosely interpret the move as a 1 standard deviation range, the textbook probability of finishing inside it is about **68.3%**.
        - That leaves about **15.9%** in each 1σ tail and about **2.3%** beyond 2σ on each side.
        """
    )


if __name__ == "__main__":
    main()
