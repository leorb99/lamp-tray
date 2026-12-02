// Script do KWin (KDE Plasma) carregado pelo lamp-tray.
// No Wayland a janela não pode escolher a própria posição; o KWin pode. Quando a janelinha
// do lamp-tray abre, ela é posicionada como os popups da bandeja: colada no painel onde está
// o cursor (o ícone clicado), alinhada a ele, sem sair da área útil da tela. Se o cursor não
// estiver num painel, ela abre centralizada nele. Também recebe o foco.

function place(w) {
    if (w.resourceClass != "lamp-tray") {
        return;
    }
    const cursor = workspace.cursorPos;
    const area = workspace.clientArea(KWin.MaximizeArea, w);
    const g = w.frameGeometry;
    const margin = 4;
    const minX = area.x + margin, maxX = area.x + area.width - g.width - margin;
    const minY = area.y + margin, maxY = area.y + area.height - g.height - margin;
    const clamp = (v, lo, hi) => Math.max(lo, Math.min(v, hi));

    // centralizada no cursor, nos dois eixos
    let x = clamp(cursor.x - g.width / 2, minX, maxX);
    let y = clamp(cursor.y - g.height / 2, minY, maxY);
    // cursor num painel (fora da área útil): encosta no painel
    if (cursor.y < area.y) {
        y = area.y + margin;
    } else if (cursor.y >= area.y + area.height) {
        y = area.y + area.height - g.height - margin;
    } else if (cursor.x < area.x) {
        x = area.x + margin;
    } else if (cursor.x >= area.x + area.width) {
        x = area.x + area.width - g.width - margin;
    }

    w.frameGeometry = { x: Math.round(x), y: Math.round(y), width: g.width, height: g.height };
    w.noBorder = true;
    w.keepAbove = true;
    w.skipTaskbar = true;
    w.skipPager = true;
    w.skipSwitcher = true;
    workspace.activeWindow = w;
}

workspace.windowAdded.connect(place);
