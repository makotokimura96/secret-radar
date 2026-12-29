"""Run: /usr/bin/python3 test_kb.py  (uses fake data, plus one temporary keyring item)"""
import http.client, importlib.machinery, importlib.util, json, subprocess, tempfile, threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

here = Path(__file__).resolve().parent
loader = importlib.machinery.SourceFileLoader("kb", str(here / "kb"))
kb = importlib.util.module_from_spec(importlib.util.spec_from_loader("kb", loader))
loader.exec_module(kb)

assert kb.parse_env("A=1 # c\nexport B='x # y'\nC=\"q=r\"\n#D=no\nE=\nF=a#b\nG= # c") == {
    "A": "1", "B": "x # y", "C": "q=r", "E": "", "F": "a#b", "G": ""}

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp) / "Working"
    (root / "shop/app/etc").mkdir(parents=True)
    (root / "shop/.env").write_text("API_KEY=abc\nAPP_NAME=shop\nDB=mysql://u:p@h/x\nEMPTY_TOKEN=\n")
    (root / "shop/auth.json").write_text(json.dumps({"http-basic": {"repo.x": {"password": "pw"}}}))
    (root / "shop/app/etc/env.php").write_text("<?php return ['crypt' => ['key' => 'k1'], 'mode' => 'dev'];")
    for i, code in enumerate(["['a' => touch($argv[1] . '.ran')]", "'touch'(__FILE__ . '.ran')", "['touch'][0]('%s.ran')", "`touch %s.ran`", '"${x}"']):
        evil = root / f"evil{i}/app/etc/env.php"
        evil.parent.mkdir(parents=True)
        evil.write_text("<?php return " + code.replace("%s", str(evil)) + ";")
    (root / "broken").mkdir()
    (root / "broken/auth.json").write_text("{")
    kb.ROOTS = [root]
    assert kb.project_secrets() == {
        "shop/.env:API_KEY": "abc", "shop/.env:DB": "mysql://u:p@h/x",
        "shop/auth.json:http-basic.repo.x.password": "pw", "shop/app/etc/env.php:crypt.key": "k1"}
    assert not list(root.rglob("*.ran"))

    kb.HOME, kb.TOKEN_FILE = Path(tmp), Path(tmp) / ".ui-token"
    with ThreadPoolExecutor(16) as pool:
        tokens = set(pool.map(lambda _: kb.ui_token(), range(200)))
    assert len(tokens) == 1 and len(tokens.pop()) >= 32 and kb.TOKEN_FILE.stat().st_mode & 0o77 == 0
    kb.TOKEN_FILE.write_text("")
    try:
        kb.ui_token()
        raise AssertionError("an empty token was accepted")
    except SystemExit:
        pass
    kb.HOME = here

name = "kb-selftest/item"
run = lambda *a, **k: subprocess.run([str(here / "kb"), *a], capture_output=True, text=True, **k)
assert run("set", name, input="line1\nline 2\n").returncode == 0
try:
    assert run("get", name).stdout == "line1\nline 2\n"
    listing = run("ls", "kb-selftest").stdout
    assert name in listing and "line1" not in listing
    token = "test-token"
    server = kb.ui_server(0, token)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    def get(path, body=None, **headers):
        c = http.client.HTTPConnection("127.0.0.1", server.server_port)
        c.request("GET" if body is None else "POST", path, body if body is None else json.dumps(body),
                  headers={k.replace("_", "-"): v for k, v in headers.items()})
        r = c.getresponse()
        return r.status, r.read().decode()
    post = lambda path, **body: get(path, body, X_KB_Token=token)[0]
    secret = f"/api/secret?name={name}"
    assert get("/")[0] == 200 and token not in get("/")[1]
    assert get("/favicon.svg")[0] == 200
    assert get(secret)[0] == get(secret, X_KB_Token="x")[0] == get("/api/index")[0] == 403
    assert get(secret, X_KB_Token=token, Host="evil.example")[0] == 403
    assert json.loads(get(secret, X_KB_Token=token)[1]) == {"value": "line1\nline 2"}
    index = get("/api/index", X_KB_Token=token)[1]
    assert name in index and "line1" not in index
    assert get("/api/secret?name=nope/x", X_KB_Token=token)[0] == 404

    assert get("/api/secret/delete", {"name": name})[0] == 403 and kb.find(name)
    assert get("/api/secret/delete", {"name": name}, X_KB_Token=token, Host="evil.example")[0] == 403 and kb.find(name)
    assert post("/api/secret/add", name=name, value="x") == 409 and kb.find(name) == "line1\nline 2"
    assert post("/api/secret/edit", name=name, value="mật khẩu") == 200 and kb.find(name) == "mật khẩu"
    assert post("/api/secret/edit", name=name, value="") == post("/api/secret/edit", name="shop/.env:K", value="x") == 400
    assert post("/api/secret/delete", name=name) == 200 and kb.find(name) is None
    assert post("/api/secret/delete", name=name) == post("/api/secret/add", name=name) == 400
    assert post("/api/secret/add", name=name, value="line1\nline 2") == 200

    with tempfile.TemporaryDirectory() as tmp:
        kb.NOTES = Path(tmp)
        f = kb.NOTES / "g.md"
        note = lambda old, new, group="g": post("/api/note", group=group, old=old, new=new)
        assert note("", "## d1\n\n  one") == note("", "## d2\n\ntwo\n") == 200
        assert f.read_text() == "# g\n\n## d1\n\n  one\n\n## d2\n\ntwo\n" and f.stat().st_mode & 0o77 == 0
        assert note("## d1\n\n  one\n\n", "## d1\n\nONE") == 200
        assert note("## d1\n\n  one\n\n", "") == 409
        assert note("", "no heading") == note("", "## x", "../x") == note("", "## x", "") == 400
        assert f.read_text() == "# g\n\n## d1\n\nONE\n\n## d2\n\ntwo\n"
        assert note("## d2\n\ntwo\n", "") == 200 and f.read_text() == "# g\n\n## d1\n\nONE\n"
        assert note("## d1\n\nONE\n", "") == 200 and not list(kb.NOTES.iterdir())
    server.shutdown()

    with tempfile.TemporaryDirectory() as tmp:
        base = ["gpg", "--quiet", "--homedir", tmp, "--batch", "--pinentry-mode", "loopback", "--passphrase"]
        kb.GPG = [*base, "test"]
        kb.NOTES = Path(tmp) / "k"
        kb.NOTES.mkdir()
        (kb.NOTES / "g.md").write_text("# g\n\n## d\n\nghi chú\n")
        kb.stored_names = lambda: [name]
        kb.cmd_backup(tmp)
        file, = Path(tmp).glob("secret-radar-*.gpg")
        assert b"line1" not in file.read_bytes() and file.stat().st_mode & 0o77 == 0
        (kb.NOTES / "g.md").unlink()
        kb.cmd_rm(name)
        kb.cmd_restore(str(file))
        assert (kb.NOTES / "g.md").read_text() == "# g\n\n## d\n\nghi chú\n" and kb.find(name) == "line1\nline 2"
        (kb.NOTES / "g.md").write_text("newer")
        kb.store(name, "newer")
        kb.cmd_restore(str(file))
        assert (kb.NOTES / "g.md").read_text() == kb.find(name) == "newer"
        evil = Path(tmp) / "evil.gpg"
        kb.gpg("--symmetric", "--output", str(evil), data=json.dumps({"notes": {"ok": "x", "../out": "x"}, "secrets": {}}).encode())
        try:
            kb.cmd_restore(str(evil))
            raise AssertionError("a path outside the notes folder was accepted")
        except SystemExit:
            assert not (Path(tmp) / "out.md").exists() and not (kb.NOTES / "ok.md").exists()
        forged = Path(tmp) / "forged.gpg"
        kb.gpg("--store", "--output", str(forged), data=json.dumps({"notes": {"ok": "x"}, "secrets": {}}).encode())
        try:
            kb.cmd_restore(str(forged))
            raise AssertionError("an unencrypted backup was accepted")
        except SystemExit:
            assert not (kb.NOTES / "ok.md").exists()
        saved = file.read_bytes()
        for broken in ([*base, "wrong"], ["false"]):
            kb.GPG = broken
            for command in (lambda: kb.cmd_restore(str(file)), *([lambda: kb.cmd_backup(tmp)] if broken == ["false"] else [])):
                try:
                    command()
                    raise AssertionError("a gpg failure was ignored")
                except SystemExit:
                    pass
        assert file.read_bytes() == saved and not list(Path(tmp).glob(".kb-backup-*"))
        subprocess.run(["gpgconf", "--homedir", tmp, "--kill", "gpg-agent"])
        kb.store(name, "line1\nline 2")
    assert run("run", f"X={name}", "--", "sh", "-c", 'test "$X" = "line1\nline 2"').returncode == 0
finally:
    assert run("rm", name).returncode == 0
assert run("get", name).returncode != 0
assert run("set", "no-group", input="x").returncode != 0
print("ok")
