import streamlit as st
import pandas as pd
import zipfile
import io
import re
from pathlib import Path
from PIL import Image

st.set_page_config(
    page_title="UEFA Data Import",
    page_icon="⚽",
    layout="wide"
)

st.title("UEFA Player Data Import")

st.caption(
    "Local snapshot importer | 2026-27 Season"
)

uploaded = st.file_uploader(
    "Upload UEFA Player Data Package",
    type=["zip"]
)

if uploaded is not None:
    try:
        with zipfile.ZipFile(
            io.BytesIO(uploaded.getvalue())
        ) as archive:

            names = archive.namelist()

            assert len(names) == len(set(names))
            assert "player_stats.csv" in names

            assert sum(
                item.file_size
                for item in archive.infolist()
            ) < 100_000_000

            assert archive.testzip() is None

            df = pd.read_csv(
                archive.open("player_stats.csv")
            )

            assert df["UEFA Player ID"].is_unique
            assert df["Season"].eq("2026-27").all()

            portraits = [
                n for n in names
                if re.fullmatch(
                    r"portraits/\d+\.jpg", n
                )
            ]

            assert len(names) == len(portraits) + 1

            for name in portraits:
                with Image.open(
                    io.BytesIO(archive.read(name))
                ) as img:
                    assert img.format == "JPEG"
                    assert max(img.size) <= 2048
                    img.verify()

            cols = st.columns(4)

            cols[0].metric("Players", len(df))
            cols[1].metric("Clubs",
                           df["UEFA Team ID"].nunique())
            cols[2].metric("Portraits", len(portraits))
            cols[3].metric("Duplicates", 0)

            st.success("Package validation passed")

            st.dataframe(
                df.head(20),
                use_container_width=True
            )

            if st.button("Save Validated Package"):
                folder = Path("assets/uefa_imports")
                folder.mkdir(
                    parents=True,
                    exist_ok=True
                )

                path = folder / (
                    "uefa_player_snapshot_2026_27.zip"
                )

                path.write_bytes(uploaded.getvalue())

                st.success(
                    "UEFA PACKAGE SAVED SUCCESSFULLY"
                )

                st.code(str(path))

    except Exception as e:
        st.error(f"Validation failed: {e}")
