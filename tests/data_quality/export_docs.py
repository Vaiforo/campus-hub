"""Export the main sections of GX Data Docs for offline viewing."""

from bs4 import BeautifulSoup


def export_page(source, destination, divergence=None):
    page = BeautifulSoup(source.read_text(encoding="utf-8"), "html.parser")
    # Keep GX tables and examples, excluding the site navigation and CDN scripts.
    content = page.select_one(".col-md-10")
    for link in content.select("a"):
        if link.get("data-toggle") == "collapse":
            link.decompose()
        else:
            link.unwrap()
    for icon in content.select("i"):
        if icon.find_parent("td"):
            icon.name = "strong"
            icon.string = "OK" if "text-success" in icon["class"] else "FAIL"
        else:
            icon.decompose()
    if divergence:
        # The original graphs require Vega from a CDN. Show the same weights offline.
        for script, key in zip(content.select("script"), ("expected", "observed"), strict=True):
            partition = divergence["details"][f"{key}_partition"]
            labels = [
                f"{label}: {weight:.2%}"
                for label, weight in zip(partition["values"], partition["weights"], strict=True)
            ]
            script.replace_with(" · ".join(labels))

    document = f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><title>Data Docs · {destination.stem}</title>
<style>
body {{font: 16px/1.5 system-ui; color: #172f42; max-width: 1080px; margin: 3em auto; padding: 1em}}
h5 {{font-size: 1.25em; margin-bottom: .5em}}
table {{border-collapse: collapse; width: 100%; margin: .5em 0}}
td, th {{text-align: left; vertical-align: top; border: 1px solid #cedae3; padding: .5em}}
th, .badge {{background: #eff5fa}}
.text-danger {{color: #ac2434}}
.text-success {{color: #086345}}
</style>
<body><h1>Great Expectations · {destination.stem}</h1>{content}</body></html>
"""
    lines = [line.rstrip() for line in document.splitlines() if line.strip()]
    destination.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(destination.as_uri())
