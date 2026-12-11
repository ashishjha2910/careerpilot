import pytest

from app.core.url_safety import UnsafeURLError, validate_public_url


def resolver_for(mapping):
    def resolve(host):
        if host not in mapping:
            raise OSError("nxdomain")
        return mapping[host]

    return resolve


PUBLIC = resolver_for({"jobs.example.com": ["93.184.215.14"], "rebind.example.com": ["93.184.215.14", "10.0.0.5"],
                       "internal.example.com": ["192.168.1.10"], "v6.example.com": ["2606:4700::6810:84e5"]})


@pytest.mark.parametrize("url", ["https://jobs.example.com/careers/123", "http://jobs.example.com:80/x",
                                 "https://v6.example.com/job"])
def test_accepts_public_urls(url):
    assert validate_public_url(url, PUBLIC) == url


@pytest.mark.parametrize(
    "url",
    [
        "ftp://jobs.example.com/file",
        "file:///etc/passwd",
        "javascript:alert(1)",
        "https://user:pass@jobs.example.com/",
        "https://jobs.example.com:8080/",
        "http://localhost/admin",
        "http://127.0.0.1/",
        "http://[::1]/",
        "http://169.254.169.254/latest/meta-data/",  # cloud metadata
        "http://10.1.2.3/",
        "http://[::ffff:127.0.0.1]/",
        "https://internal.example.com/",
        "https://rebind.example.com/",  # any private answer is rejected
        "https://does-not-exist.example.com/",
        "http://printer.local/",
        "",
    ],
)
def test_rejects_unsafe_urls(url):
    with pytest.raises(UnsafeURLError):
        validate_public_url(url, PUBLIC)
