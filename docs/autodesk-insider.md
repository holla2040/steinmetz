# Things to post to Autodesk Insider

Where the Fusion Electronics API stops short and a library job has to be done by hand, or by driving the mouse. Seen on Fusion 2707.1.23 unless noted.
Nothing here has been posted yet. Check each one again on the current build before posting.

## Missing from the API

| What we need | What happens today | What it costs |
|---|---|---|
| **Create a 3D package and attach it to a footprint** | `Packages3d` has only `count` and `item` | Each model means driving the Save dialog, the 3D editor and *Finish* with the mouse |
| **Attach an existing 3D package to a device** | `Device.packages3d` can only be read. A model links by itself only to devices that use the footprint when the model is made | 15 devices needed *Replace Package*, one dialog each |
| **Change a device's footprint in place** | No setter found | Add a new version, copy pins and attributes, compare, then delete the old one |
| **Read what is selected in the schematic or board** | `ui.activeSelections` is empty there | A ULP writes the group to a file, and the parts must be group-selected |
| **Create an electronics design, schematic or board** | No method found; only the UI's command definitions | Fire the command, then poll until the document appears |
| **Search the hub, or list a project's files safely** | Walking folders through the API took minutes and hung Fusion | Ask the user to search in the data panel |
| **Answer or close a dialog** | `activeCommand` can be read, not filled in or closed | One unexpected dialog blocks every later script |
| **Take a picture of a board or footprint** | `activeViewport` is `None` in the PCB editor | `EXPORT IMAGE` through the command line |
| **Undo for electronics** | The MCP server's undo does nothing there | `UNDO;` as a command, or reopen the saved version |

## Bugs to report

- **`deleteMe()` on a device, a version or a 3D package can delete a footprint that is in use,** and still return `True`. Seen four times on 2026-12-16.
- **`REMOVE '<name>.p3d';` crashed Fusion.** So an unused 3D package can't be removed, and neither can the footprint it belongs to.
- **Reading the pins of about 415 devices in one script hung Fusion** until it was restarted.
- **`DataFile.parentProject` fails with `InternalValidationError`** for some seconds after `saveAs`.
- **`TEXT` in the footprint editor ignores the alignment setting.**
- **An older CAM job fails from a script** with "illegal number". Fusion's own example job works.

## Library update

- **A renamed or deleted device is skipped almost silently.** The only notice is a small yellow triangle, and the part still reports the new library version.
- **The update empties the copper pours.** `RATSNEST` doesn't refill them.
- **There is no way to say "this old part is now that new part, turned 90 degrees".** We keep our own map and tool for it.
