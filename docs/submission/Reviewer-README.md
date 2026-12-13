# SwarmFlow · CyberPirates

[Open the public project source](https://github.com/CSEKosmoCode/SwarmFlow/tree/69e91a8d9910e3382d60edf4027c53b8d8d7ee19). No login is required. This is a project-file submission. The MP4 shows the local application running with synthetic data and synthetic narration. No setup is needed to watch.

Use **SwarmFlow.zip** for the exact demo. It adds junction clicks and a trail audit to the public version. All runs use the same simulation and policies as the measured engine at `ab30ced`. To run that version, extract the ZIP, enter its SwarmFlow directory and use Python 3.12 in a fresh virtual environment.

```bash
python -m pip install --require-hashes -r requirements.txt
python -m streamlit run app.py
```

1. Run **Routing fork → Bypass opportunity** with seed **101**. Choose **SwarmFlow** in the replay. Compare 36 s with 44 s. At event 66 click junction **J** or select `decision:P01:d1` to see the measured arrival.
2. Run **Closure during traversal**. Choose **Static shortest distance**, then **Next closure** and **Next event**. The queued request cancels at 10 s.
3. Run **Normal** and **Peak congestion** with seed **1001**. Download the evidence ZIP. Compare the SwarmFlow event digest with the matching row in `docs/submission/heldout_v1/metrics.csv`.
4. Open **Held-out results** for all 400 simulated waves. Switch from static to live queue routing and then to SwarmFlow without trails. Scroll down to see when trail memory changed a decision.

For an offline check, the ZIP includes `examples/fork/` with the five policy exports, `examples/static-bypass.csv` with the queue screen on report page 1 and `examples/search/` with the decision comparisons. In that screen, count each order once per seed if any wait strictly exceeds the extra walk around its gate. These are simulated opportunities. Actual outcomes are in the paired results.
