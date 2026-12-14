"""The one definition of the run banners (no dependencies: the exporter and the Django loader both import it)."""

BANNERS = {
    "val": "France validation split. These are selection numbers, not results: parameters were chosen "
           "on these same chips.",
    "test": "France test split: results, read once",
    "synthetic": "Synthetic sample: not real data, not a result.",
}

# Added for the Austria and Punjab runs (extension design 3.2, R18). The three keys above are unchanged, byte for byte.
BANNERS["at-test"] = "Austria test split: results, read once; transfer and local parameters"
BANNERS["unlabelled"] = ("Unscored illustration: no ground truth exists for these tiles. Parameters frozen on France; "
                         "not a result.")
