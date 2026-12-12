# Remove Rigset

Back to the [README](../README.md#install).

Do these in order. The first two lines stop the panel and its helpers; the clean-up lines remove what Rigset may have left outside the plugin folder.

    omarchy bar remove io.github.sirallap.rigset
    omarchy plugin disable io.github.sirallap.rigset
    ~/.config/omarchy/plugins/io.github.sirallap.rigset/helpers/yeti-ctl autostart off   # if "Start with the computer" is on

Clean up the user units (they point into the plugin folder):

    systemctl --user list-units 'rigset-*' 'yeti-*' --all
    systemctl --user disable --now <unit>            # for each one listed
    rm -f ~/.config/systemd/user/rigset-*.service ~/.config/systemd/user/yeti-*.service
    systemctl --user daemon-reload

Then remove the plugin:

    omarchy plugin remove io.github.sirallap.rigset

To also drop the udev rules, delete `/etc/udev/rules.d/61-sirallap-rigset-*.rules` (and `60-sirallap-uinput.rules`) as root, then `sudo udevadm control --reload`.
Backups stay in `~/.local/state/io.github.sirallap.rigset/` until you delete them. The "Undo setup" link of each device removes what Set up installed: its udev rules, and with `pacman -Rns --noconfirm` only the packages Set up itself installed (not packages you had before). A package that another detected device still needs stays.
