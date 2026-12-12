// All tile entry for productivity mouse: DPI, SmartShift wheel, thumb wheel, gestures, Easy-Switch, apps. The All bento draws one tile per entry of Devices.list (qml/Devices.qml) with detected true.
// Presence rule: add the entry ONLY while the helper's `detect` says found. Off = no entry = no tile, no rail pill, no page.
// 1) qml/Devices.qml, command of `proc`: append   printf '\\n@@@\\n'; timeout 20 python3 -I "$N" detect 2>/dev/null   and pass Th.helper("<name>-ctl") as $N
//    (the next free part number, K below; the monitor is part 5).
// 2) qml/Devices.qml, parseDevices(), next to the monitor block:
//
//    let ac = null
//    try { ac = JSON.parse(String(parts.length > K ? parts[K] : "{}").trim() || "{}") } catch (x) { ac = null }
//    if (ac && ac.found) out.push({ id: "acme-mouse-productivity", name: "Acme Office Mouse", short: "Acme Office Mouse", kind: "mouse", link: "bluetooth", detected: true })
//
//    TODO: id = a slug of the model (stable), name = what the device calls itself, short = the tile title. Add the kind to `rank` if it is new.
// 3) qml/AllHome.qml, info(e, size): the tile shows a big text and a sub line. Add a branch only if the default (name + link) is not enough:
//
//    } else if (e.id === "acme-mouse-productivity") {
//      r.big = e.short; r.sub = r.connText
//    }
//
// 4) The page routing (qml/RigsetPanel.qml): one line, like the others:  AcmeMouseProductivityPage { id: acmepage; y: 56; visible: root.isAcme; active: visible && root.opened; e: root.curDev }
//    plus `isAcme` (curDev.id === "acme-mouse-productivity"), the term in pageView, and `!root.isAcme` in the DevRoute visible line.
//    The page's `present` stays false until the helper answered, so a stale page never shows data of a device that left.
