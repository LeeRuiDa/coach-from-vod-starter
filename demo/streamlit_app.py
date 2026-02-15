from __future__ import annotations

import json
import pathlib
import tempfile
from typing import Optional

import pandas as pd
import streamlit as st

from vod_highlighter.config import load_app_config, load_profile, load_thresholds
from vod_highlighter.pipeline import run_pipeline
from vod_highlighter.utils.logging import setup_logging


st.set_page_config(page_title="VOD Highlighter", layout="wide")

st.title("Coach from VOD — Valorant Highlight Detector (Baseline)")

st.markdown(
    """Upload an mp4 (permissioned footage), select a HUD profile, and run the baseline pipeline.
Outputs: events timeline + exported clips."""
)

cfg_path = st.sidebar.text_input("Config path", "configs/default.yaml")
profile_name = st.sidebar.selectbox("HUD profile", ["1920x1080", "2560x1440"])

uploaded = st.file_uploader("Upload VOD (.mp4)", type=["mp4"])
local_path = st.text_input("...or local path to mp4 (if running locally)", "")

run_btn = st.button("Run detection")

if run_btn:
    if uploaded is None and not local_path:
        st.error("Provide an mp4 upload or a local path.")
        st.stop()

    cfg = load_app_config(pathlib.Path(cfg_path))
    thr = load_thresholds(cfg.paths.thresholds)
    prof = load_profile(cfg.paths.hud_profiles, profile_name)

    # Prepare input file path
    if uploaded is not None:
        tmp_dir = pathlib.Path(tempfile.mkdtemp(prefix="vodhl_"))
        input_mp4 = tmp_dir / "input.mp4"
        input_mp4.write_bytes(uploaded.getbuffer())
    else:
        input_mp4 = pathlib.Path(local_path)
        if not input_mp4.exists():
            st.error(f"File not found: {input_mp4}")
            st.stop()

    out_dir = pathlib.Path("outputs") / "streamlit_run"
    setup_logging(log_file=out_dir / "logs" / "run.log", level=cfg.project.log_level)

    st.info(f"Running... outputs will be in {out_dir}")
    artifacts = run_pipeline(
        input_mp4=input_mp4,
        profile=prof,
        cfg=cfg,
        thr=thr,
        out_dir=out_dir,
    )

    # Display events
    pred_path = artifacts.events_path
    pred = json.loads(pred_path.read_text(encoding="utf-8"))
    events = pd.DataFrame(pred.get("events", []))
    st.subheader("Detected events")
    if len(events) == 0:
        st.warning("No events detected. Calibrate HUD regions and capture templates.")
    else:
        st.dataframe(events, use_container_width=True)

    st.download_button(
        "Download events_pred.json",
        data=pred_path.read_bytes(),
        file_name="events_pred.json",
        mime="application/json",
    )

    # Clips
    st.subheader("Exported clips")
    clips = sorted((artifacts.clips_dir).glob("*.mp4"))
    if not clips:
        st.info("No clips exported.")
    else:
        for cp in clips:
            with st.expander(cp.name):
                st.video(str(cp))
                st.download_button(
                    f"Download {cp.name}",
                    data=cp.read_bytes(),
                    file_name=cp.name,
                    mime="video/mp4",
                    key=cp.name,
                )
