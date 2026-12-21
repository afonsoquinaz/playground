"""Shared paths and logging for the Playground editor scripts."""

import os

import unreal

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_DIR = os.path.dirname(SCRIPTS_DIR)
PROJECT_DIR = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
SAVED_DIR = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir())

# Downloaded third-party source files (Poly Haven, CC0). Git-ignored: they are fetched on demand.
DOWNLOAD_DIR = os.path.join(REPO_DIR, "third_party", "polyhaven")
# Source textures made for this project (committed).
TEXTURE_SRC_DIR = os.path.join(REPO_DIR, "assets_src", "textures")


def log(msg):
    unreal.log(f"[pg] {msg}")


def warn(msg):
    unreal.log_warning(f"[pg] {msg}")
