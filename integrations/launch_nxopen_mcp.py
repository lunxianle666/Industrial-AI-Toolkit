"""Run the installed NXOpen MCP v0.2.0 against its existing read-only index."""

import argparse
import ipaddress
import json
import os
from pathlib import Path
import sqlite3
import sys
from importlib.metadata import version


FILE_MUTATIONS = {
    "os.mkdir", "os.rmdir", "os.remove", "os.rename", "os.link", "os.symlink",
    "os.truncate", "os.chmod", "os.utime", "os.chown",
}
PROCESS_LAUNCHES = {
    "subprocess.Popen", "os.exec", "os.fork", "os.posix_spawn", "os.spawn",
    "os.startfile", "os.startfile/2", "os.system",
}
NETWORK_EVENTS = {
    "socket.bind", "socket.connect", "socket.sendto", "socket.getaddrinfo",
    "socket.gethostbyname", "socket.gethostbyaddr", "socket.getnameinfo",
}
WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND


def is_loopback(address):
    host = address[0] if isinstance(address, tuple) and address else address
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def guard(allowed_uri, event, args):
    if event in FILE_MUTATIONS or event in PROCESS_LAUNCHES:
        raise PermissionError("NXOpen read-only launcher rejected " + event)
    if event == "open" and isinstance(args[2], int) and args[2] & WRITE_FLAGS:
        raise PermissionError("NXOpen launcher permits read-only file handles")
    if event == "sqlite3.connect" and args[0] != allowed_uri:
        raise PermissionError("NXOpen launcher permits only the configured read-only index")
    if event in NETWORK_EVENTS:
        address = args[1] if event in {"socket.bind", "socket.connect", "socket.sendto"} else args[0]
        if not is_loopback(address):
            raise PermissionError("NXOpen launcher permits loopback sockets only")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", type=Path, required=True,
                        help="Path to an existing version-1 exact-stage.db")
    parser.add_argument("--state", type=Path, help="Optional managed installation state")
    args = parser.parse_args()
    if args.state:
        state = json.loads(args.state.read_text(encoding="utf-8-sig"))
        current = state.get("current") or {}
        if state.get("schema") != 1 or "nxopen-mcp" not in current.get("enabled", []):
            parser.error("The managed installation or its MCP module is disabled")
    index = args.index.resolve(strict=True)
    if not index.is_file():
        parser.error("The NXOpen index must be an existing regular file")
    if version("nxopen-mcp") != "0.2.0":
        parser.error("Use the installed nxopen-mcp v0.2.0 environment")
    sys.dont_write_bytecode = True
    # The server uses stdio. Windows asyncio may establish a loopback socket pair.
    uri = index.as_uri() + "?mode=ro&immutable=1"
    sys.addaudithook(lambda event, args: guard(uri, event, args))

    from mcp.types import ToolAnnotations
    from nxopen_mcp.retrieval.hybrid import HybridSearcher
    from nxopen_mcp.retrieval.store import Store
    from nxopen_mcp.server import create_server, format_member

    class ReadOnlyStore(Store):
        def __init__(self, connection):
            self.db_path = index
            self.conn = connection

    class IdentifierSearcher(HybridSearcher):
        def search(self, query, top_k=10, namespace=None):
            return super().search(query, top_k, namespace, channels={"exact"})

    with sqlite3.connect(uri, uri=True) as connection:
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA query_only = ON")
        store = ReadOnlyStore(connection)
        store.check_schema_version()
        searcher = IdentifierSearcher(store, embedder=None)
        server = create_server(store, searcher)

        def search_api(query: str, namespace: str | None = None, top_k: int = 10) -> str:
            """Offline search for NXOpen identifiers, e.g. CreateConstraint or ComponentPositioner."""
            results = searcher.search(query, top_k=top_k, namespace=namespace)
            if not results:
                return "No matching identifier. Try an English API identifier or get_class/get_member."
            return "\n\n".join(format_member(member) for member in results)

        # Keep all four tool names while correcting the search description for this mode.
        server.remove_tool("search_api")
        server.add_tool(search_api, annotations=ToolAnnotations(readOnlyHint=True))
        server.run(transport="stdio")


if __name__ == "__main__":
    main()
