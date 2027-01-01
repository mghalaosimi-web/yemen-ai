from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "app" / "static" / "js" / "yemen-ai-unified-runtime.js"


def _voice_merge_function_source() -> str:
    html = TEMPLATE.read_text(encoding="utf-8")
    start = html.index("  function normalizeVoiceWords(value) {")
    end = html.index("  function startVoiceRecording() {", start)
    return html[start:end]


def test_voice_recognition_uses_overlap_aware_segment_merging() -> None:
    html = TEMPLATE.read_text(encoding="utf-8")
    assert "mergeVoiceTranscriptSegments(segments)" in html
    assert "for (let i = 0; i < ev.results.length; i++)" in html
    assert "txt += ev.results[i][0].transcript" not in html


def test_arabic_cumulative_and_overlapping_speech_segments_are_not_duplicated() -> None:
    node = shutil.which("node")
    if not node:
        pytest.skip("Node.js is unavailable; browser-level speech test is not runnable.")
    helper = _voice_merge_function_source()
    cases = [
        {
            "segments": [
                "السلام",
                "السلام",
                "السلام عليكم",
                "السلام عليكم ورحمة الله",
                "السلام عليكم ورحمة الله وبركاته",
            ],
            "expected": "السلام عليكم ورحمة الله وبركاته",
        },
        {
            "segments": ["السلام عليكم", "عليكم ورحمة الله", "ورحمة الله وبركاته"],
            "expected": "السلام عليكم ورحمة الله وبركاته",
        },
        {
            "segments": ["أهلاً وسهلاً", "كيف حالك اليوم؟"],
            "expected": "أهلاً وسهلاً كيف حالك اليوم؟",
        },
        {
            "segments": ["مرحبا كيف حالك اليوم", "كيف حالك"],
            "expected": "مرحبا كيف حالك اليوم",
        },
    ]
    script = (
        helper
        + "\nconst cases = "
        + json.dumps(cases, ensure_ascii=False)
        + ";\n"
        + "for (const item of cases) {\n"
        + "  const actual = mergeVoiceTranscriptSegments(item.segments);\n"
        + "  if (actual !== item.expected) {\n"
        + "    process.stderr.write(JSON.stringify({expected:item.expected, actual}) + '\\n');\n"
        + "    process.exit(1);\n"
        + "  }\n"
        + "}\n"
    )
    subprocess.run([node, "-e", script], check=True, capture_output=True, text=True)
