import urllib.request

urls_to_check = [
    "https://myklaticrete.com/dealers/",
    "https://myklaticrete.com/locate-us/",
    "https://myklaticrete.com/dealer-locator/",
    "https://myklaticrete.com/store-locator/",
    "https://myklaticrete.com/where-to-buy/",
    "https://myklaticrete.com/locate-dealer/",
    "https://myklaticrete.com/products/tile-adhesive/",
    "https://myklaticrete.com/products/tile-grout/",
    "https://myklaticrete.com/product-category/tile-adhesive/",
    "https://myklaticrete.com/product-category/tile-grout/",
]

for u in urls_to_check:
    req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            ct = resp.headers.get("content-type", "")
            print(f"{u:55} -> Status: {resp.status} | Final: {resp.geturl()[:60]} | Content-Type: {ct}")
    except urllib.error.HTTPError as e:
        print(f"{u:55} -> HTTPError: {e.code}")
    except Exception as e:
        print(f"{u:55} -> Exception: {e}")
