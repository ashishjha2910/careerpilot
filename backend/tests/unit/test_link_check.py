from app.core.link_check import check_link

PUBLIC = lambda host: ["93.184.215.14"]  # noqa: E731


def fetcher(responses):
    calls = []

    def fetch(url, method, ip=None):
        calls.append((url, method))
        r = responses[(url, method)] if (url, method) in responses else responses[url]
        if isinstance(r, Exception):
            raise r
        return r

    fetch.calls = calls
    return fetch


def test_ok():
    r = check_link("https://docs.example.com/", fetcher({"https://docs.example.com/": (200, None)}), PUBLIC)
    assert r.status == "ok" and r.http_status == 200


def test_head_rejected_falls_back_to_get():
    f = fetcher({("https://x.example/", "HEAD"): (405, None), ("https://x.example/", "GET"): (200, None)})
    assert check_link("https://x.example/", f, PUBLIC).status == "ok"
    assert [m for _, m in f.calls] == ["HEAD", "GET"]


def test_redirect_followed_and_revalidated():
    f = fetcher({"https://a.example/": (301, "/new"), "https://a.example/new": (200, None)})
    r = check_link("https://a.example/", f, PUBLIC)
    assert r.status == "redirected" and r.final_url == "https://a.example/new"


def test_redirect_to_private_address_is_blocked():
    def resolver(host):
        return ["10.0.0.1"] if host == "internal.example" else ["93.184.215.14"]

    f = fetcher({"https://a.example/": (302, "https://internal.example/admin")})
    r = check_link("https://a.example/", f, resolver)
    assert r.status == "blocked"


def test_broken_and_unreachable():
    assert check_link("https://a.example/", fetcher({"https://a.example/": (404, None)}), PUBLIC).status == "broken"
    assert check_link("https://a.example/", fetcher({"https://a.example/": OSError("refused")}), PUBLIC).status == "broken"


def test_unsafe_url_never_fetched():
    f = fetcher({})
    assert check_link("http://127.0.0.1/", f, PUBLIC).status == "blocked"
    assert f.calls == []


def test_redirect_loop():
    f = fetcher({"https://a.example/": (302, "https://a.example/")})
    assert check_link("https://a.example/", f, PUBLIC).status == "broken"
