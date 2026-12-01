"""Автотесты Cartoon Studio v2 (БД, миграция, полный FFmpeg-рендер со всеми эффектами)."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from app import db
from app.services.renderer import render_project


class CartoonStudioTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="cs_test_v2_"))
        self.db_path = self.tmp / "studio_test.db"
        db.init_db(self.db_path)

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _make_media(self) -> dict[str, Path]:
        v1 = self.tmp / "s1.mp4"
        v2 = self.tmp / "s2.mp4"
        intro = self.tmp / "intro.mp4"
        outro = self.tmp / "outro.mp4"
        a1 = self.tmp / "a1.mp3"
        a2 = self.tmp / "a2.mp3"
        sfx = self.tmp / "pop.mp3"
        bgm = self.tmp / "bgm.mp3"
        logo = self.tmp / "logo.png"

        cmds = [
            ["ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=navy:s=720x1280:d=2.2", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(v1), "-loglevel", "error"],
            ["ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=darkgreen:s=1280x720:d=2.2", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(v2), "-loglevel", "error"],
            ["ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=black:s=720x1280:d=0.8", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(intro), "-loglevel", "error"],
            ["ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=maroon:s=720x1280:d=0.8", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(outro), "-loglevel", "error"],
            ["ffmpeg", "-y", "-f", "lavfi", "-i", "sine=frequency=440:duration=1.3", str(a1), "-loglevel", "error"],
            ["ffmpeg", "-y", "-f", "lavfi", "-i", "sine=frequency=520:duration=1.3", str(a2), "-loglevel", "error"],
            ["ffmpeg", "-y", "-f", "lavfi", "-i", "sine=frequency=880:duration=0.4", str(sfx), "-loglevel", "error"],
            ["ffmpeg", "-y", "-f", "lavfi", "-i", "sine=frequency=220:duration=1.2", str(bgm), "-loglevel", "error"],
            ["ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=yellow:s=128x128:d=0.1", "-frames:v", "1", str(logo), "-loglevel", "error"],
        ]
        for c in cmds:
            subprocess.run(c, check=True)
        return {
            "v1": v1, "v2": v2, "intro": intro, "outro": outro,
            "a1": a1, "a2": a2, "sfx": sfx, "bgm": bgm, "logo": logo,
        }

    def test_full_v2_render_pipeline(self) -> None:
        m = self._make_media()
        ch = db.create_character("Лисенок", "cute orange fox", "Pixar 3D", "Voice 1", db_path=self.db_path)
        self.assertEqual(ch["name"], "Лисенок")

        proj = db.create_project("Эпизод 1", "Тест полного v2 рендера", "shorts", db_path=self.db_path)
        scenes = db.replace_project_scenes(
            proj["id"],
            [
                {"character_name": "Лисенок", "image_prompt": "fox 1", "motion_prompt": "zoom", "dialogue": "Привет мир! Это тест субтитров."},
                {"character_name": "Лисенок", "image_prompt": "fox 2", "motion_prompt": "pan", "dialogue": "И плавный переход работает!"},
            ],
            db_path=self.db_path,
        )

        db.update_scene(
            scenes[0]["id"],
            {"video_path": str(m["v1"]), "audio_path": str(m["a1"]), "sfx_path": str(m["sfx"]), "trim_start": 0.2, "trim_end": 0.2},
            db_path=self.db_path,
        )
        db.update_scene(
            scenes[1]["id"],
            {"video_path": str(m["v2"]), "audio_path": str(m["a2"]), "trim_start": 0.1, "trim_end": 0.1},
            db_path=self.db_path,
        )
        db.update_project(
            proj["id"],
            {
                "music_path": str(m["bgm"]),
                "music_volume": 0.2,
                "music_ducking": 1,
                "subtitles_enabled": 1,
                "transition_type": "fade",
                "transition_duration": 0.4,
                "color_preset": "warm_cartoon",
                "logo_path": str(m["logo"]),
                "logo_position": "top_right",
                "logo_opacity": 0.8,
                "intro_path": str(m["intro"]),
                "outro_path": str(m["outro"]),
            },
            db_path=self.db_path,
        )

        full_proj = db.get_project(proj["id"], db_path=self.db_path)
        out_mp4 = self.tmp / "final_v2.mp4"
        res = render_project(full_proj, out_mp4)

        self.assertTrue(out_mp4.exists())
        self.assertEqual(res["scenes_count"], 2)
        self.assertEqual(res["transition"], "fade")
        self.assertTrue(res["ducking"])

        probe = subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height", "-of", "compact", str(out_mp4)],
            text=True,
        )
        self.assertIn("codec_type=video|width=1080|height=1920", probe)
        self.assertIn("codec_type=audio", probe)


if __name__ == "__main__":
    unittest.main()
