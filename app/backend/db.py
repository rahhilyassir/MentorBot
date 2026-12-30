# -*- coding: utf-8 -*-
"""Persistance SQLite de l'historique des analyses — Projet H."""
import json
import sqlite3
from datetime import datetime

from . import config


def _conn():
    con = sqlite3.connect(str(config.DB_PATH), timeout=10)
    con.row_factory = sqlite3.Row
    return con


def init_db():
    con = _conn()
    try:
        con.execute("""CREATE TABLE IF NOT EXISTS analyses (
            id TEXT PRIMARY KEY, created_at TEXT, label TEXT, confidence REAL,
            test_status TEXT, question TEXT, speech TEXT, payload TEXT)""")
        con.commit()
    finally:
        con.close()


def save_analysis(result):
    con = _conn()
    try:
        con.execute("INSERT OR REPLACE INTO analyses (id, created_at, label, confidence, test_status, question, speech, payload) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (
                        result["id"], result["timestamp"], result.get("classification", {}).get("label"),
                        result.get("classification", {}).get("confidence"),
                        result.get("tests", {}).get("status"), result.get("question") or "",
                        (result.get("behavior") or {}).get("speech", ""),
                        json.dumps(result, ensure_ascii=False)))
        con.commit()
    finally:
        con.close()


def list_history(limit=12):
    con = _conn()
    try:
        rows = con.execute("SELECT id, created_at, label, confidence, test_status, question, speech FROM analyses "
                           "ORDER BY created_at DESC LIMIT ?", (int(limit),)).fetchall()
        return [dict(r) for r in rows]
    finally:
        con.close()


def get_analysis(aid):
    con = _conn()
    try:
        row = con.execute("SELECT payload FROM analyses WHERE id = ?", (aid,)).fetchone()
        return json.loads(row["payload"]) if row else None
    finally:
        con.close()
