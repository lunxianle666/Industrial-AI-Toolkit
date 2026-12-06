"""Rebuild a local exact NX Open index from authorized local documentation."""
import argparse
import os
from pathlib import Path
import sqlite3
import tempfile
from importlib.metadata import version

from nxopen_mcp.indexer.inheritance import build_chains, extract_bases
from nxopen_mcp.indexer.parser import parse_doc_xml
from nxopen_mcp.retrieval.store import Store


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--managed-docs", type=Path, required=True)
    cli.add_argument("--output", type=Path, required=True)
    cli.add_argument("--inheritance", action="store_true")
    args = cli.parse_args()
    if version("nxopen-mcp") != "0.2.0":
        cli.error("Use nxopen-mcp 0.2.0")
    xmls = sorted(args.managed_docs.glob("NXOpen*.xml"))
    dlls = sorted(args.managed_docs.glob("NXOpen*.dll"))
    if not xmls or (args.inheritance and not dlls) or args.output.exists():
        cli.error("Provide local NX XMLs, optional DLLs and a new output file")
    with tempfile.TemporaryDirectory(dir=args.output.parent,prefix=".index-") as tmp:
        db = Path(tmp) / "index.db"
        store = Store(db)
        try:
            store.create_schema()
            store.insert_members([record for xml in xmls for record in parse_doc_xml(xml)])
            if args.inheritance:
                store.insert_inheritance(build_chains(extract_bases(dlls)))
            member_count = store.conn.execute("SELECT count(*) FROM members").fetchone()[0]
            inheritance_count = store.conn.execute("SELECT count(*) FROM inheritance").fetchone()[0]
            if not member_count or not store.get_class("NXOpen.Session"):
                raise RuntimeError("NXOpen.Session is missing from the rebuilt index")
        finally:
            store.conn.close()
        with sqlite3.connect(db) as connection:
            if connection.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise RuntimeError("Rebuilt index failed SQLite integrity check")
        connection.close()
        os.link(db,args.output)
    print("XML files:",len(xmls),"members:",member_count,"inheritance:",inheritance_count)


if __name__ == "__main__":
    main()

