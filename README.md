# Notification History for Home Assistant

Home Assistant forgets a persistent notification as soon as you dismiss it or
restart. Notification History records them all, so you can go back and read them.

> **Beta:** this is an early version, so expect changes and the occasional bug. Please
> [report problems](https://github.com/kylerobi/ha-notification-history/issues).

<p>
  <img src="images/phone.png" alt="The history page on a phone" width="300">
</p>

![The history page on a computer](images/desktop.png)

- A sidebar page with search and Active/Past filters
- A dashboard card
- **Dismiss all** clears every notification that's showing, and keeps them in the history
- Shows when each notification was dismissed, replaced by an update, or cleared by a restart
- Runs locally, with nothing sent anywhere

Requires Home Assistant 2026.12 or newer.

## Install

### From the Marketplace

HACS is built into Home Assistant as the **Marketplace** since 2026.11.

[![Open this repository in the Marketplace](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=kylerobi&repository=ha-notification-history&category=integration)

1. Select the button above, or open the **Marketplace**, choose **Custom repositories** from its
   menu, and add `https://github.com/kylerobi/ha-notification-history` as an **Integration**.
   Home Assistant asks you to connect GitHub first if you haven't already.
2. Install **Notification History**, then restart Home Assistant.
3. Add the integration:

   [![Add the integration](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=notification_history)

   Or go to **Settings > Devices & services > Add integration** and pick **Notification History**.
4. Refresh your browser, or restart the phone app.

### By hand

Copy `custom_components/notification_history` into the `custom_components` folder
in your Home Assistant config folder, then follow steps 2 (restart only) to 4.

Recording starts when you add the integration. It can't recover notifications you
dismissed before that.

### Betas

To try new versions early, open **Notification History** in the Marketplace and choose
**Include pre-releases** from its menu. Betas can have bugs. Choose **Exclude pre-releases**
to stop getting them.

## Dashboard card

The card is available as soon as the integration is added, with no resource to set up:

```yaml
type: custom:notification-history-card
```

| Option | What it does |
| --- | --- |
| `title` | Heading at the top of the card |
| `max_height` | Height in pixels, after which the list scrolls inside the card |
| `transparent` | `true` removes the card background, for use inside pop-ups |

There's a [Bubble Card pop-up example](examples/bubble-card-popup.yaml) too.

## Settings

Use the gear on the integration's page.

| Setting | Default | |
| --- | --- | --- |
| Keep for (days) | 90 | 0 keeps notifications forever |
| Most notifications to keep | 2000 | The oldest are deleted first |
| Show in the sidebar | On | |

## Good to know

- The same notification sent again while it's still showing is counted (3×)
  instead of listed again. If its text changes, both versions are kept.
- Any signed-in user can read the history, the same as Home Assistant's own
  notifications. Only admins can delete from it.
- `sensor.active_notifications` is the number of notifications showing now.
- The `notification_history.clear` action deletes past notifications. Set
  `older_than_days` to keep recent ones.
- History is stored in `.storage/notification_history` in your config folder, so it's
  included in backups. Deleting the integration deletes the history.

## License

[MIT](LICENSE)
