# SwarmFlow · CyberPirates

[Open the public source for the measured prototype](https://github.com/CSEKosmoCode/SwarmFlow/tree/ab30ced9b610d2b38ea0a85f9665a16bc374f652). No login is required. This is a project-file submission. The MP4 shows the local application running with synthetic data and synthetic narration. No setup is needed to watch.

The adjacent **SwarmFlow.zip** includes the same simulation and policies plus the replay shortcuts and held-out results tab shown in the video. To run that version, extract the ZIP, enter its SwarmFlow directory and use Python 3.12 in a fresh virtual environment.

```bash
python -m pip install --require-hashes -r requirements.txt
python -m streamlit run app.py
```

1. Run **Routing fork → Bypass opportunity** with seed **101**. Choose **SwarmFlow** in the replay. Compare 36 s with 44 s. At event 66 select the first decision to see the measured arrival.
2. Run **Closure during traversal**. Choose **Static shortest distance**, then **Next closure** and **Next event**. The queued request cancels at 10 s.
3. Run **Normal** and **Peak congestion** with seed **1001**. Download the evidence ZIP. Compare the SwarmFlow event digest with the matching row in `docs/submission/heldout_v1/metrics.csv`.
4. Open **Held-out results** for all 400 simulated waves. Switch from static to live queue routing and then to SwarmFlow without trails. All four peak median paired changes are zero in the last comparison.
