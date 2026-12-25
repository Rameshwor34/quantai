# Verified public source package extraction

The M1000 archive delivered in the Dot conversation contains exact public source at commit `0a17be6b73b5693b42214f147fbf5f244caa0b45`. Its independently verified SHA-256 is:

```text
088ce6db795b6cce874f2774b1b3e5343ea42f764ada7f41b06c20c520a2a984
```

The exact source inventory SHA-256 is:

```text
a171b8ce35f82d2cd68b2ef3d081ddf55e43221be7c65c5d59c1cd74f8f418b7
```

From a checkout with M1040 or later package tooling, use the commands below; replace the file and directory names with their actual paths. The destination parent must already exist and the named extraction directory **must not exist**. These verifier/extractor paths need no installed scientific packages.

```powershell
python -I -S -B scripts/build_public_source_package.py verify --file "QuantAI_M1000_Public_Source.zip" --expected-sha256 088ce6db795b6cce874f2774b1b3e5343ea42f764ada7f41b06c20c520a2a984

python -I -S -B scripts/build_public_source_package.py extract --file "QuantAI_M1000_Public_Source.zip" --expected-sha256 088ce6db795b6cce874f2774b1b3e5343ea42f764ada7f41b06c20c520a2a984 --directory "QuantAI_M1000_Extracted"

python -I -S -B scripts/build_public_source_package.py verify-extracted --directory "QuantAI_M1000_Extracted" --expected-archive-sha256 088ce6db795b6cce874f2774b1b3e5343ea42f764ada7f41b06c20c520a2a984 --expected-inventory-sha256 a171b8ce35f82d2cd68b2ef3d081ddf55e43221be7c65c5d59c1cd74f8f418b7
```

The complete extraction marker records the exact package and inventory pins after successful byte readback. It is not a certificate of installed dependencies, source provenance beyond the verified archive, or execution of research. If a write fails, the new partial directory may remain without a completion marker; do not treat it as verified. Existing directories are never overwritten or automatically deleted. Subsequent added/modified files make this exact snapshot check fail, as intended; use a separate working copy for edits.

No Git history, raw market/graph data, credentials, installed dependencies or compiled output is in the archive. This is a public source snapshot, not permission to use third-party datasets or distribute commercially. The package has no root license text; confirm applicable terms before commercial use.
