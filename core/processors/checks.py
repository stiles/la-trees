"""Compare a new file with the place boundary and the last version."""

import geopandas as gpd
import shapely


def summarize(trees):
    is_tree = trees["site_status"] == "tree"
    status = trees["site_status"].value_counts()
    named = trees.loc[is_tree, "common_name"].notna().mean() if is_tree.any() else 0
    return {
        "sites": len(trees),
        "trees": int(is_tree.sum()),
        "status": {k: int(v) for k, v in status.items()},
        "species_share": round(float(named) * 100, 2),
        "repeated_points": int(trees.geometry.duplicated().sum()),
    }


def compare(new, old):
    """Count sites added, removed and changed, matched by source_id."""
    columns = ["site_status", "species_raw"]
    a = new.set_index("source_id")
    b = old.set_index("source_id")
    both = a.index.intersection(b.index)
    a_both, b_both = a.loc[both], b.loc[both]
    changed = (a_both[columns].fillna("") != b_both[columns].fillna("")).any(axis=1)
    became = lambda now, before: int(
        ((a_both["site_status"] == now) & (b_both["site_status"] == before)).sum()
    )
    moved = (
        a_both.geometry.to_crs(2229).distance(b_both.geometry.to_crs(2229), align=False) > 10
    )
    return {
        "added": len(a.index.difference(b.index)),
        "removed": len(b.index.difference(a.index)),
        "changed": int(changed.sum()),
        "moved_over_10_feet": int(moved.sum()),
        "tree_to_vacant_or_stump": became("vacant", "tree") + became("stump", "tree"),
        "vacant_or_stump_to_tree": became("tree", "vacant") + became("tree", "stump"),
    }


def share_inside(trees, boundary, buffer_feet):
    area = boundary.to_crs(2229).union_all().buffer(buffer_feet)
    shapely.prepare(area)
    return float(trees.to_crs(2229).within(area).mean())


def find_problems(trees, summary, last, boundary, settings):
    """Return reasons not to replace the last version. An empty list is a pass."""
    problems = []
    if trees["source_id"].isna().any() or trees["source_id"].duplicated().any():
        problems.append("source_id has blank or repeated values")
    empty = int((trees.geometry.isna() | trees.geometry.is_empty).sum())
    if empty:
        problems.append(f"{empty:,} records have no location")
    inside = share_inside(trees, boundary, settings["boundary_buffer_feet"])
    summary["share_inside"] = round(inside * 100, 2)
    if inside < settings["min_share_inside"]:
        problems.append(f"only {inside:.1%} of points are inside the boundary")
    if last.get("trees"):
        change = summary["trees"] / last["trees"] - 1
        if abs(change) > settings["max_tree_change"]:
            problems.append(f"tree count changed {change:+.1%}, from {last['trees']:,} to {summary['trees']:,}")
    if last.get("species_share"):
        drop = last["species_share"] - summary["species_share"]
        if drop > settings["max_species_drop"]:
            problems.append(f"share of trees with a species fell {drop:.1f} points")
    return problems
