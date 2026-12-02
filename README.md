# Options Expected Move — Web Deployment

This is a Streamlit app. It reads market and options-chain data through `yfinance` (Yahoo Finance).

## Deploy it with Streamlit Community Cloud

1. Sign in to GitHub and create a **private** repository (recommended unless you have permission to publish the source publicly).
2. Upload `app.py`, `requirements.txt`, this `README.md`, and the `.streamlit` folder to the repository's root.
3. Open https://share.streamlit.io/ and sign in with GitHub.
4. Choose **Create app**, select your repository and branch, and set the main file path to `app.py`.
5. Select **Deploy**. Streamlit will install the packages from `requirements.txt` and publish a browser URL.
6. Open the URL on your phone or computer.

No API key is configured or required by this version. The app relies on Yahoo Finance data access through `yfinance`; availability, completeness, and timing are controlled by that provider and are not guaranteed.

## Run locally

```bash
python -m pip install -r requirements.txt
streamlit run app.py
```

## Notes

- The app currently uses the ATM straddle midpoint method: call midpoint + put midpoint.
- The daily, weekly, and monthly expiries are selected from the available listed expirations.
- The app's `±1σ` and `±2σ` chart labels are illustrative projections based on the straddle estimate, not calibrated statistical confidence intervals.
- Expected move is a range estimate, not a directional forecast.
- Preserve the original creator attribution and comply with the source's distribution terms.
