# poetk-campaign-buddy

A campaign companion for [poetk](../../README.md). It follows your own route
through the Path of Exile 2 campaign and shows the notes for where you are,
and comes with an editor for routes on the overlay.

See the [user guide](../../docs/campaign-buddy.md) for how to use it.

## Zone data

The list of campaign zones in `src/poetk_campaign_buddy/zones.json` comes from
the [Path of Exile 2 Wiki](https://www.poe2wiki.net/), licensed under
[CC BY-NC-SA 3.0](https://creativecommons.org/licenses/by-nc-sa/3.0/).
Regenerate it after a game update with:

```sh
uv run python -m poetk_campaign_buddy.update_zones
```
