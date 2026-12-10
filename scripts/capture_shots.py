"""Capture the workflow screenshots from a running ComfyUI.

Dev-only, needs Playwright and a ComfyUI with the packs the workflows use. Loads
each workflow into the page, clears the error state and shoots the canvas at 2x,
then runs make_shots.py over the raw PNGs.
"""

from __future__ import annotations

import argparse
import importlib
import json
import logging
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

LOGGER = logging.getLogger("capture_shots")

ROOT = Path(__file__).resolve().parent.parent
WORKFLOW_DIR = ROOT / "workflows"
SOURCE_DIR = ROOT / "docs" / "images" / "src" / "shots"
MAKE_SHOTS = ROOT / "scripts" / "make_shots.py"

DEFAULT_URL = "http://127.0.0.1:8189"
VIEWPORT = {"width": 1600, "height": 1000}
DEVICE_SCALE_FACTOR = 2
CANVAS_SELECTOR = "#graph-canvas"
SUFFIX = "-upai.json"

# Pack hint per custom node type. Extend when a new pack joins the workflows.
NODE_PACKS = {
    "Power Lora Loader (rgthree)": "rgthree-comfy",
    "CLIPLoaderGGUF": "ComfyUI-GGUF",
    "UnetLoaderGGUF": "ComfyUI-GGUF",
    "ImageResizeKJv2": "ComfyUI-KJNodes",
    "ImageSharpenKJ": "ComfyUI-KJNodes",
    "GrowMaskWithBlur": "ComfyUI-KJNodes",
    "GetImageSizeAndCount": "ComfyUI-KJNodes",
    "SimpleCalculatorKJ": "ComfyUI-KJNodes",
    "ResizeImageMaskNode": "ComfyUI-KJNodes",
    "StringConcatenate": "ComfyUI-KJNodes",
    "GMFSS Fortuna VFI": "ComfyUI-Frame-Interpolation",
    "AutoDownloadBiRefNetModel": "ComfyUI_BiRefNet_ll",
    "GetMaskByBiRefNet": "ComfyUI_BiRefNet_ll",
    "DepthAnythingV2Preprocessor": "comfyui_controlnet_aux",
    "SeedVR2LoadDiTModel": "ComfyUI-SeedVR2_VideoUpscaler",
    "SeedVR2LoadVAEModel": "ComfyUI-SeedVR2_VideoUpscaler",
    "SeedVR2VideoUpscaler": "ComfyUI-SeedVR2_VideoUpscaler",
    "LTXAddVideoICLoRAGuide": "ComfyUI-LTXVideo",
    "LTXVTiledFusionSampler": "ComfyUI-LTXVideo",
    "LTXVSpatioTemporalTiledVAEDecode": "ComfyUI-LTXVideo",
    "MiniMaxH3CropTo32": "ComfyUI-H3-Motion-Context-MultiRef",
    "MiniMaxH3StartCanvasSelector": "ComfyUI-H3-Motion-Context-MultiRef",
    "MiniMaxH3StartMaskedContext": "ComfyUI-H3-Motion-Context-MultiRef",
}

# ComfyUI frontend 1.58.5 settings that hide the overlays in the shot.
SETTINGS = {
    "Comfy.Workflow.WarnAboutMissingNodes": False,
    "Comfy.Workflow.WarnAboutMissingModels": False,
    "Comfy.Minimap.Visible": False,
    "Comfy.Graph.CanvasInfo": False,
    "Comfy.Graph.CanvasMenu": False,
    "Comfy.Node.Badges": False,
    "Comfy.ColorPalette": "dark",
    "Comfy.LinkRenderMode": 0,
}

_CLEAR_ERRORS_JS = """() => {
    const app = window.app;
    for (const node of app.graph._nodes) {
        node.has_errors = false;
        if ('nodeErrors' in node) {
            node.nodeErrors = null;
        }
    }
    if (app.extensionManager.lastNodeErrors) {
        app.extensionManager.lastNodeErrors.value = null;
    }
    if (app.extensionManager.lastExecutionError) {
        app.extensionManager.lastExecutionError.value = null;
    }
    // Frontend 1.58.5: missingModelStore.ts:22 store, clearMissingModels 264-274,
    // missingNodesErrorStore.ts:26 store, setMissingNodeTypes 36-40.
    const pinia = document.querySelector('#vue-app').__vue_app__.config.globalProperties.$pinia;
    pinia._s.get('missingModel').clearMissingModels();
    pinia._s.get('missingNodesError').setMissingNodeTypes([]);
}"""


def discover_slugs(workflow_dir: Path) -> tuple[str, ...]:
    """Every saved workflow stem, the default shot list."""
    return tuple(sorted(path.name[: -len(SUFFIX)] for path in workflow_dir.glob(f"*{SUFFIX}")))


def group_shot_name(slug: str, group: str) -> str:
    """File name of a group shot, one per workflow group."""
    cleaned = re.sub(r"[^a-z0-9]+", "-", group.lower()).strip("-")

    return f"{slug}--{cleaned}.png"


def _pack_for(node_type: str) -> str:
    if node_type.startswith("UPAI"):
        return "unplatform-ai-provider-node"

    return NODE_PACKS.get(node_type, "pack unknown")


def check_node_types(
    graph: dict[str, Any], object_info: dict[str, Any]
) -> tuple[list[tuple[str, str]], int]:
    """Missing node types with their pack, and the exit code those imply."""
    missing = sorted({node["type"] for node in graph["nodes"] if node["type"] not in object_info})
    entries = [(node_type, _pack_for(node_type)) for node_type in missing]

    return entries, (1 if entries else 0)


def group_node_ids(graph: dict[str, Any], bounding: list[float]) -> list[int]:
    """Ids of the nodes whose position falls inside a group rectangle."""
    x, y, width, height = bounding
    ids: list[int] = []
    for node in graph["nodes"]:
        pos = node.get("pos") or [0, 0]
        if x <= pos[0] <= x + width and y <= pos[1] <= y + height:
            ids.append(node["id"])

    return ids


def _playwright() -> Any:
    """Import Playwright lazily, it is a separate dev dependency."""
    try:
        return importlib.import_module("playwright.sync_api").sync_playwright
    except ImportError:
        raise SystemExit("playwright is required: pip install playwright") from None


def _chromium(playwright: Any) -> Any:
    return playwright.chromium.launch(channel="chromium", args=["--disable-gpu"])


def _apply_settings(page: Any) -> None:
    page.evaluate(
        """(settings) => {
            const manager = window.app.extensionManager;
            for (const [id, value] of Object.entries(settings)) {
                try {
                    manager.setting.set(id, value);
                } catch (error) {
                    console.warn('setting not applied', id, error);
                }
            }
        }""",
        SETTINGS,
    )


def _load_graph(page: Any, graph: dict[str, Any], name: str) -> None:
    page.evaluate(
        "(arg) => window.app.loadGraphData(arg.graph, true, true, arg.name)",
        {"graph": graph, "name": name},
    )
    page.evaluate("() => new Promise(r => requestAnimationFrame(r))")


def _fit(page: Any, node_ids: list[int]) -> None:
    page.evaluate(
        """(ids) => {
            const app = window.app;
            const nodes = ids.length
                ? ids.map((id) => app.graph.getNodeById(id)).filter(Boolean)
                : app.graph._nodes;
            app.canvas.fitViewToSelectionAnimated(nodes, 1, 0);
        }""",
        node_ids,
    )
    page.evaluate("() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")


def _shoot(page: Any, destination: Path) -> Path:
    destination.parent.mkdir(parents=True, exist_ok=True)
    page.locator(CANVAS_SELECTOR).screenshot(path=str(destination))
    LOGGER.info("wrote %s", destination.name)

    return destination


def capture_workflow(page: Any, graph: dict[str, Any], slug: str, *, groups: bool) -> list[Path]:
    _load_graph(page, graph, slug)
    page.evaluate(_CLEAR_ERRORS_JS)
    _fit(page, [])
    written = [_shoot(page, SOURCE_DIR / f"{slug}.png")]
    if not groups:
        return written

    for group in graph.get("groups", []):
        title = group.get("title") or ""
        if not title:
            continue
        ids = group_node_ids(graph, group.get("bounding") or [])
        if not ids:
            continue
        _fit(page, ids)
        written.append(_shoot(page, SOURCE_DIR / group_shot_name(slug, title)))

    return written


def _report_missing(slug: str, missing: list[tuple[str, str]]) -> None:
    LOGGER.error("skip %s: missing node types", slug)
    for node_type, pack in missing:
        LOGGER.error("  %s: %s", node_type, pack)


def _run_make_shots(slugs: list[str]) -> None:
    command = [sys.executable, str(MAKE_SHOTS)]
    for slug in slugs:
        command += ["--slug", slug]
    subprocess.run(command, check=False)  # noqa: S603


def run(args: argparse.Namespace) -> int:
    slugs = tuple(args.slugs) if args.slugs else discover_slugs(WORKFLOW_DIR)
    sync_playwright = _playwright()
    captured: list[str] = []
    failures = 0
    with sync_playwright() as playwright:
        browser = _chromium(playwright)
        try:
            context = browser.new_context(
                viewport=VIEWPORT,
                device_scale_factor=DEVICE_SCALE_FACTOR,
                color_scheme="dark",
            )
            page = context.new_page()
            page.goto(args.url, wait_until="load")
            page.wait_for_function(
                "() => window.app && window.app.graph && window.app.extensionManager"
            )
            _apply_settings(page)
            object_info = page.request.get(f"{args.url.rstrip('/')}/object_info").json()
            for slug in slugs:
                graph = json.loads((WORKFLOW_DIR / f"{slug}{SUFFIX}").read_text(encoding="utf-8"))
                missing, exit_code = check_node_types(graph, object_info)
                if exit_code:
                    failures += 1
                    _report_missing(slug, missing)
                    continue
                capture_workflow(page, graph, slug, groups=args.groups)
                captured.append(slug)
            context.close()
        finally:
            browser.close()

    if captured:
        _run_make_shots(captured)

    return 1 if failures else 0


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default=DEFAULT_URL, help="running ComfyUI base URL")
    parser.add_argument("--slugs", nargs="+", help="workflow stems, default every file")
    parser.add_argument("--groups", action="store_true", help="also shoot each workflow group")
    args = parser.parse_args()
    raise SystemExit(run(args))


if __name__ == "__main__":
    main()
