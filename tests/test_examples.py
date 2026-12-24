"""@summary Verify authored project closure and portable package installation."""

import argparse
import hashlib
from pathlib import Path
import re
import subprocess
import tempfile
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[1]
EXPECTED = {
    "LuauExample",
    "PropApiExample",
    "TOMLExample",
    "TypeScriptExample",
    "BaseApiExample",
    "RegionEngineProbe",
    "RegionEnvironmentProbe",
    "RegionExampleSuperFlat",
    "FilmicGradeShader",
}

# Verified retail build pin from Simoder crates/simoder-d3d9/src/config.rs; a shader pack targets
# exactly this build, so an edited example cannot silently pin a different game executable or .text.
PACK_GAME_PIN = {
    "game_build": "10.3.6.0",
    "game_file_sha256": "4e5f136a7bf58a52c4b97ed9c9a615a118d4a696e13aa8caa6a0a51fd4516d35",
    "game_text_sha256": "d187c19201972abebcaa2fa5d8e38263d7a0b0fc3b6803d646636afb14c49d39",
}

LEGACY_FILES = {
    "BaseApiExample/README.md",
    "BaseApiExample/mod.toml",
    "BaseApiExample/scripts/init.luau",
    "FilmicGradeShader/README.md",
    "FilmicGradeShader/mod.toml",
    "FilmicGradeShader/scripts/init.luau",
    "FilmicGradeShader/shader-packs/filmic-grade/pack.toml",
    "FilmicGradeShader/shader-packs/filmic-grade/shaders/filmic_grade.hlsl",
    "FilmicGradeShader/shader-packs/filmic-grade/shaders/filmic_tint.hlsl",
    "FilmicGradeShader/shader-packs/filmic-grade/shaders/hejl_grade.hlsl",
    "LuauExample/mod.toml",
    "LuauExample/scripts/greeting.luau",
    "LuauExample/scripts/main.luau",
    "PropApiExample/mod.toml",
    "PropApiExample/scripts/main.luau",
    "RegionEngineProbe/README.md",
    "RegionEngineProbe/mod.toml",
    "RegionEngineProbe/scripts/init.luau",
    "RegionEnvironmentProbe/README.md",
    "RegionEnvironmentProbe/mod.toml",
    "RegionEnvironmentProbe/scripts/init.luau",
    "TOMLExample/mod.toml",
    "TypeScriptExample/mod.toml",
    "TypeScriptExample/scripts/greeting.ts",
    "TypeScriptExample/scripts/main.ts",
    "TypeScriptExample/scripts/simoder.d.ts",
}
SCHEMA4_SUFFIXES = {".toml", ".md", ".png", ".png"}

# Canonical symbol dictionary names (verified against Simoder `simoder-formats::symbol_dictionary`):
# `building.sanitizer` is the verified Sanitizer PROP resource and `prop.upkeep_cost` its verified
# float maintenance/operating-cost property. Canonical names need no `[symbols.*]` aliases.
CANONICAL_PATCH_SYMBOLS = {
    "building.sanitizer": {"prop.upkeep_cost"},
}


def pathlib_suffix(relative):
    """@summary Final suffix of a repository-relative path.

    @param relative POSIX relative path.
    @return Suffix including the dot, or an empty string.
    """
    name = relative.rsplit("/", 1)[-1]
    return "." + name.rsplit(".", 1)[-1] if "." in name else ""


def contained(base, relative):
    """@summary Resolve a project-relative regular file without escaping its owner.

    @param base Owning project directory.
    @param relative Declared source path.
    @return Existing contained regular file.
    """
    path = Path(relative)
    if path.is_absolute() or ".." in path.parts or "\\" in relative or ":" in relative:
        raise ValueError(f"Unsafe path: {relative}")
    resolved = (base / path).resolve()
    resolved.relative_to(base.resolve())
    if not resolved.is_file():
        raise ValueError(f"Missing source: {relative}")
    return resolved


def is_valid_pack_id(value):
    """@summary Check the strict v1 pack id grammar.

    @param value Candidate pack id.
    @return Whether value matches [a-z0-9][a-z0-9._-]{0,63}.
    """
    return isinstance(value, str) and re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,63}", value) is not None


def is_valid_source_path(value):
    """@summary Mirror the pack loader's safe relative HLSL payload path rule.

    @param value Candidate payload source path.
    @return Whether value is a normalized relative path under shaders/ ending in .hlsl.
    """
    if not isinstance(value, str) or not value or len(value) > 256:
        return False
    if "\\" in value or ":" in value or not value.startswith("shaders/"):
        return False
    if not value.lower().endswith(".hlsl"):
        return False
    for component in value.split("/"):
        if not component or component in (".", "..") or component.endswith((".", " ")):
            return False
        if any(ord(char) < 32 or char in '*?"<>|' for char in component):
            return False
    return True


def target_id_valid(value, stage, byte_count):
    """@summary Check the optional target display id against its stage and byte length.

    @param value Candidate <ps3|vs3>:<16 lowercase hex>:<bytes> id.
    @param stage Target stage token.
    @param byte_count Target program byte length.
    @return Whether the id is well-formed and consistent.
    """
    if not isinstance(value, str):
        return False
    parts = value.split(":")
    if len(parts) != 3:
        return False
    prefix, fnv, size = parts
    expected_prefix = "ps3" if stage == "ps" else "vs3"
    return (
        prefix == expected_prefix
        and re.fullmatch(r"[0-9a-f]{16}", fnv) is not None
        and re.fullmatch(r"[0-9]+", size) is not None
        and int(size) == byte_count
    )


class ExamplesTest(unittest.TestCase):
    """@summary Check semantic authoring inputs without compiling or running mods."""

    def test_projects_and_inputs(self):
        """@summary Validate manifests, owner-local modules and canonical scalar symbol references."""
        projects = ROOT / "examples"
        self.assertEqual({p.name for p in projects.iterdir()}, EXPECTED)
        ids = set()
        for project in projects.iterdir():
            manifest = tomllib.loads((project / "mod.toml").read_text(encoding="utf-8"))
            if manifest["schemaVersion"] == 4:
                self.assertEqual(manifest["contract"], "simoder.region")
                self.assertTrue(manifest["regions"])
                # Schema 4 trees may ship authored UI artwork under `images/`
                # (`RegionExampleSuperFlat`); every other top-level entry is optional provenance.
                self.assertEqual(
                    {p.name for p in project.iterdir()},
                    {"mod.toml", "regions", "locale"}
                    | ({"PROVENANCE.md"} if (project / "PROVENANCE.md").exists() else set())
                    | ({"images"} if (project / "images").is_dir() else set()),
                )
                for entry in manifest["regions"]:
                    region = project / "regions" / entry["name"]
                    self.assertTrue((region / "region.toml").is_file())
                    self.assertTrue((region / "terrain.png").is_file())
                    self.assertTrue(any((region / "cities").glob("*/city.toml")))
                continue
            self.assertEqual(manifest["schemaVersion"], 2)
            self.assertEqual(manifest["format"], "simoder.authoring")
            identifier = manifest["metadata"]["id"]
            self.assertNotIn(identifier, ids)
            ids.add(identifier)
            if "scripts" in manifest:
                script = manifest["scripts"]
                extension = {"luau": ".luau", "typescript": ".ts"}[script["language"]]
                entry = contained(project, script["entry"])
                self.assertEqual(entry.suffix, extension)
                for source in (project / "scripts").glob("*" + extension):
                    text = source.read_text(encoding="utf-8")
                    imports = re.findall(r'require\(["\']([^"\']+)["\']\)', text)
                    imports += re.findall(r'from\s+["\']([^"\']+)["\']', text)
                    for imported in imports:
                        self.assertTrue(imported.startswith("./"), imported)
                        contained(project, (source.parent.relative_to(project) / (imported + extension)).as_posix())
            else:
                aliases = manifest.get("symbols", {})
                resources = {r["name"] for r in aliases.get("resources", [])}
                properties = {p["name"] for p in aliases.get("properties", [])}
                self.assertTrue(manifest["patches"])
                for patch in manifest["patches"]:
                    target = patch["target"]
                    target_name = target["name"] if isinstance(target, dict) else target
                    self.assertIn(target_name, resources | set(CANONICAL_PATCH_SYMBOLS))
                    self.assertNotIn("0x", target_name.lower())
                    for prop in patch["properties"]:
                        self.assertIn(prop["name"], properties | CANONICAL_PATCH_SYMBOLS.get(target_name, set()))
                        self.assertNotIn("0x", prop["name"].lower())
                        self.assertEqual(prop["operation"], "set")
                        self.assertIsInstance(prop["value"], (int, float))

    def test_canonical_prop_examples(self):
        """@summary Require canonical dictionary names and current capability gating in the PROP examples."""
        prop_project = ROOT / "examples/PropApiExample"
        prop_manifest = tomllib.loads((prop_project / "mod.toml").read_text(encoding="utf-8"))
        toml_project = ROOT / "examples/TOMLExample"
        toml_text = (toml_project / "mod.toml").read_text(encoding="utf-8")
        toml_manifest = tomllib.loads(toml_text)
        for manifest in (prop_manifest, toml_manifest):
            self.assertNotIn("symbols", manifest)
            self.assertNotIn("0x", str(manifest).lower())
        self.assertEqual(set(prop_manifest["requiredCapabilities"]), {"props.read", "props.write"})
        self.assertEqual(toml_manifest["patches"][0]["target"], "building.sanitizer")
        self.assertEqual(toml_manifest["patches"][0]["properties"][0]["name"], "prop.upkeep_cost")
        self.assertNotIn("0x", toml_text.lower())
        script = (prop_project / "scripts/main.luau").read_text(encoding="utf-8")
        self.assertIn("api.props.capabilities()", script)
        self.assertIn('api.props.getFloat("building.sanitizer", "prop.upkeep_cost")', script)
        self.assertIn('api.props.setFloat("building.sanitizer", "prop.upkeep_cost", 345)', script)
        for stale in ("simoder.props", "game.props.float", '"sanitizer"', "operatingCost", "0x"):
            self.assertNotIn(stale, script)
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for canonical in ("building.sanitizer", "prop.upkeep_cost"):
            self.assertIn(canonical, readme)

    def test_content_boundary(self):
        """@summary Reject symlinks, executables, asset payloads and unowned source kinds."""
        files = list((ROOT / "examples").rglob("*"))
        actual = {p.relative_to(ROOT).as_posix() for p in files if p.is_file()}
        region_files = {
            path for path in actual
            if path.startswith("examples/RegionExample")
        }
        self.assertEqual({path.removeprefix("examples/") for path in actual - region_files}, LEGACY_FILES)
        for path in files:
            self.assertFalse(path.is_symlink(), str(path))
            if not path.is_file():
                continue
            relative = path.relative_to(ROOT).as_posix()
            if relative in region_files:
                self.assertIn(path.suffix, SCHEMA4_SUFFIXES, relative)
                if path.suffix == ".png":
                    self.assertEqual(path.read_bytes()[:8], b"\x89PNG\r\n\x1a\n", relative)
                elif path.suffix == ".png":
                    self.assertGreater(path.stat().st_size, 0, relative)
                    self.assertEqual(path.read_bytes()[:8], b"\x89PNG\r\n\x1a\n", relative)
                else:
                    path.read_text(encoding="utf-8")
            else:
                self.assertIn(path.suffix, {".toml", ".luau", ".ts", ".md", ".hlsl"})
                path.read_text(encoding="utf-8")
        for relative in sorted(region_files):
            self.assertNotIn(pathlib_suffix(relative), {".package", ".scmod"})
        for project in (ROOT / "examples").glob("RegionExample*"):
            self.assertTrue((project / "mod.toml").is_file(), str(project))
            self.assertFalse((project / "city.egb").exists(), str(project))
        self.assertTrue((ROOT / "examples/TypeScriptExample/scripts/simoder.d.ts").is_file())

    def test_shader_packs(self):
        """@summary Validate renderer-bridge shader packs against strict v1 manifest and tree rules."""
        pack_roots = sorted((ROOT / "examples").glob("*/shader-packs/*"))
        self.assertTrue(pack_roots, "expected at least one shader pack")
        seen_pack_ids = set()
        for pack in pack_roots:
            self.assertTrue(pack.is_dir(), str(pack))
            self.assertFalse(pack.is_symlink(), str(pack))
            self.assertTrue(is_valid_pack_id(pack.name), pack.name)
            self.assertNotIn(pack.name, seen_pack_ids)
            seen_pack_ids.add(pack.name)
            owner_manifest = tomllib.loads((pack.parents[1] / "mod.toml").read_text(encoding="utf-8"))
            self.assertIn("renderer.shader", owner_manifest.get("requiredCapabilities", []),
                          f"{pack.name}: owning mod must declare renderer.shader")
            files = list(pack.rglob("*"))
            regular = []
            for path in files:
                self.assertFalse(path.is_symlink(), str(path))
                self.assertFalse(getattr(path.lstat(), "st_file_attributes", 0) & 0x400, str(path))
                if path.is_file():
                    regular.append(path)
            self.assertLessEqual(len(regular), 128, str(pack))
            self.assertLessEqual(sum(path.stat().st_size for path in regular), 8 * 1024 * 1024, str(pack))
            names = {path.relative_to(pack).as_posix() for path in regular}
            self.assertIn("pack.toml", names)
            self.assertEqual(names - {"pack.toml"} - {name for name in names if name.startswith("shaders/")},
                             set(), f"unexpected files in {pack}")
            manifest_bytes = (pack / "pack.toml").read_bytes()
            self.assertLessEqual(len(manifest_bytes), 64 * 1024)
            manifest = tomllib.loads(manifest_bytes.decode("utf-8"))
            self.assertEqual(set(manifest), {"schema", "pack", "overrides"})
            self.assertEqual(type(manifest["schema"]), int)
            self.assertEqual(manifest["schema"], 1)
            info = manifest["pack"]
            self.assertEqual(set(info), set(PACK_GAME_PIN) | {"id", "name", "version"})
            self.assertEqual(info["id"], pack.name)
            for key in ("name", "version"):
                self.assertTrue(isinstance(info[key], str) and 0 < len(info[key].encode("utf-8")) <= 128, key)
            for key, expected in PACK_GAME_PIN.items():
                self.assertEqual(info[key], expected, key)
            overrides = manifest["overrides"]
            self.assertIsInstance(overrides, list)
            self.assertTrue(1 <= len(overrides) <= 64)
            seen_targets, seen_ids = set(), set()
            for index, override in enumerate(overrides):
                label = f"{pack.name} overrides[{index}]"
                self.assertEqual(set(override), {"target", "payload"}, label)
                target, payload = override["target"], override["payload"]
                self.assertIsInstance(target, dict, label)
                self.assertIsInstance(payload, dict, label)
                self.assertLessEqual(set(target), {"stage", "match", "sha256", "bytes", "role", "id"}, label)
                self.assertIn(target.get("stage"), ("ps", "vs"), label)
                match = target.get("match", "baseline")
                self.assertIn(match, ("baseline", "input"), label)
                self.assertRegex(target.get("sha256", ""), r"\A[0-9a-f]{64}\Z", label)
                byte_count = target.get("bytes")
                self.assertIs(type(byte_count), int, label)
                self.assertTrue(8 <= byte_count <= 32768 and byte_count % 4 == 0, label)
                if "role" in target:
                    self.assertRegex(target["role"], r"\A[\x21-\x7e]{1,64}\Z", label)
                if "id" in target:
                    self.assertTrue(target_id_valid(target["id"], target["stage"], byte_count), label)
                    self.assertNotIn((target["stage"], target["id"]), seen_ids, label)
                    seen_ids.add((target["stage"], target["id"]))
                target_key = (target["stage"], match, target["sha256"], byte_count)
                self.assertNotIn(target_key, seen_targets, label)
                seen_targets.add(target_key)
                self.assertEqual(set(payload), {"kind", "source", "entry", "sha256"}, label)
                self.assertEqual(payload["kind"], "hlsl", label)
                source = payload["source"]
                self.assertTrue(is_valid_source_path(source), f"{label}: {source!r}")
                self.assertIn(source, names, f"{label}: source not in pack tree")
                self.assertRegex(payload.get("entry", ""), r"\A[A-Za-z_][A-Za-z0-9_]{0,63}\Z", label)
                self.assertRegex(payload.get("sha256", ""), r"\A[0-9a-f]{64}\Z", label)
                data = (pack / source).read_bytes()
                self.assertLessEqual(len(data), 1024 * 1024, label)
                self.assertEqual(hashlib.sha256(data).hexdigest(), payload["sha256"],
                                 f"{label}: payload digest mismatch")
        self.assertIn("filmic-grade", seen_pack_ids)

    def test_maintained_text_hygiene(self):
        """@summary Keep maintained docs and example sources free of private paths and task references."""
        paths = [ROOT / "README.md", ROOT / "llms.txt", ROOT / "scripts/generate_schema4_examples.py"]
        for pattern in ("examples/**/*.md", "examples/**/*.toml", "examples/**/*.hlsl",
                        "examples/**/*.luau", "examples/**/*.ts"):
            for path in ROOT.glob(pattern):
                if path.name != "simoder.d.ts":
                    paths.append(path)
        forbidden = {
            "private evidence directory": r"\.analysis",
            "machine-absolute path": r"(?i)\b[a-z]:[\\/]",
            "task or branch reference": r"\b(?:T\d+|A137)\b|#\d+|\bagent/",
            "internal repository path": r"(?i)(?:MiamiCenter|TailedKarpier|gitea)",
        }
        for path in paths:
            text = path.read_text(encoding="utf-8")
            relative = path.relative_to(ROOT).as_posix()
            for label, pattern in forbidden.items():
                self.assertIsNone(re.search(pattern, text), f"{relative}: {label}")

    def test_path_rejection(self):
        """@summary Ensure hostile manifest paths cannot read another owner or host file."""
        for relative in ("../LICENSE", "C:/Windows/win.ini", "/etc/passwd", "scripts\\main.ts"):
            with self.assertRaises(ValueError):
                contained(ROOT / "examples/TypeScriptExample", relative)


def verify_install(build):
    """@summary Install to temporary staging and verify legacy relative file closure.

    @param build Configured CMake build directory.
    """
    build = build.resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix="simoder-examples-", dir=build) as temporary:
        subprocess.run(["cmake", "--install", str(build), "--prefix", temporary], check=True)
        stage = Path(temporary)
        expected = {p.relative_to(ROOT).as_posix() for p in (ROOT / "examples").rglob("*") if p.is_file()}
        expected |= {"licenses/Simoder-Mod-Examples/LICENSE", "licenses/Simoder-Mod-Examples/README.md", "licenses/Simoder-Mod-Examples/sdk.lock.json"}
        actual = {p.relative_to(stage).as_posix() for p in stage.rglob("*") if p.is_file()}
        if actual != expected:
            raise AssertionError(f"Installation layout differs: {actual ^ expected}")
        for source in (ROOT / "examples").rglob("*"):
            if source.is_file() and source.read_bytes() != (stage / source.relative_to(ROOT)).read_bytes():
                raise AssertionError(f"Installed source changed: {source}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--install-build", type=Path)
    args, remaining = parser.parse_known_args()
    if args.install_build:
        verify_install(args.install_build)
    else:
        unittest.main(argv=[__file__] + remaining)
