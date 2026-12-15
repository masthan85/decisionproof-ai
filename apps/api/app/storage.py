"""Encrypted document storage with Google Tink AEAD (AES-256-GCM), as the design system's security guide advises.

Each file is sealed with associated data that binds it to its workspace, event and content hash, so a file copied
to another record fails to open. Associated data is authenticated, not secret.

Key handling: a production deployment must supply a KMS-protected keyset. For local development and the
hackathon demo, a cleartext keyset is created in the data folder with owner-only permissions; this is labelled
as development-only in docs/SECURITY.md.
"""
from __future__ import annotations

import io
import os
from pathlib import Path

import tink
from tink import aead, cleartext_keyset_handle

aead.register()
_KEYSET_PATH = Path(os.getenv("DOC_KEYSET_PATH", Path(__file__).resolve().parents[1] / "data" / "doc-keyset.json"))
_primitive = None
MODE = "unset"


def _aead():
    global _primitive, MODE
    if _primitive is not None:
        return _primitive
    raw = os.getenv("DOC_KEYSET_JSON")
    if raw:
        handle = cleartext_keyset_handle.read(tink.JsonKeysetReader(raw))
        MODE = "keyset from environment"
    elif _KEYSET_PATH.exists():
        handle = cleartext_keyset_handle.read(tink.JsonKeysetReader(_KEYSET_PATH.read_text()))
        MODE = "local development keyset"
    else:
        handle = tink.new_keyset_handle(aead.aead_key_templates.AES256_GCM)
        _KEYSET_PATH.parent.mkdir(parents=True, exist_ok=True)
        buf = io.StringIO()
        cleartext_keyset_handle.write(tink.JsonKeysetWriter(buf), handle)
        fd = os.open(_KEYSET_PATH, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(buf.getvalue())
        MODE = "local development keyset"
    _primitive = handle.primitive(aead.Aead)
    return _primitive


def _context(workspace_id: int, event_id: int, sha256: str) -> bytes:
    return f"decisionproof|document|w{workspace_id}|e{event_id}|{sha256}".encode()


def seal(data: bytes, workspace_id: int, event_id: int, sha256: str) -> bytes:
    return _aead().encrypt(data, _context(workspace_id, event_id, sha256))


def open_sealed(blob: bytes, workspace_id: int, event_id: int, sha256: str) -> bytes:
    return _aead().decrypt(blob, _context(workspace_id, event_id, sha256))


def write_document(path: Path, data: bytes, workspace_id: int, event_id: int, sha256: str) -> Path:
    sealed = path.with_name(path.name + ".sealed")
    sealed.write_bytes(seal(data, workspace_id, event_id, sha256))
    return sealed


def read_document_bytes(path: str, workspace_id: int, event_id: int, sha256: str) -> bytes:
    p = Path(path)
    blob = p.read_bytes()
    return open_sealed(blob, workspace_id, event_id, sha256) if p.name.endswith(".sealed") else blob
