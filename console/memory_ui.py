"""Memory reader and world-class Memory Nebula integrated with the console's three theme families."""

EN = {
    '记忆星云画布': 'Memory nebula canvas',
    '主题簇筛选': 'Topic cluster filter',
    '星云视图控制': 'Nebula viewport controls',
    '全部主题': 'All topics',
    '放大星云': 'Zoom in nebula',
    '缩小星云': 'Zoom out nebula',
    '适应画布': 'Fit to view',
    '重置焦点': 'Reset focus',
    '重新读取': 'Reload',
    '重新读取星云': 'Reload nebula',
    '经典视图': 'Classic view',
    '切换经典星云视图': 'Switch to classic nebula iframe',
    '记忆节点详情': 'Memory node details',
    '关闭节点详情': 'Close node details',
    '直接关联': 'Direct connections',
    '暂无直接关联节点': 'No direct connections yet',
    '在文字模式查看 →': 'Open in text view →',
    '仅看该主题': 'Isolate topic',
    '显示全部主题': 'Show all topics',
    '正在构建记忆星云…': 'Building memory nebula…',
    '暂无可展示的记忆节点': 'No memory nodes available yet',
    '点击“更新记忆文档”同步记忆，或切换到文字模式查看。': 'Click “Sync memory” to build documents, or switch to text view.',
    '切回文字模式': 'Switch to text view',
    '返回星云画布': 'Back to native nebula',
    '个节点': ' nodes',
    '条关联': ' links',
    '个主题簇': ' clusters',
    '星云图谱': 'Galaxy graph',
    '目录星图': 'Catalog constellation',
    '匹配': 'Matched',
    '权重': 'Weight',
    '置信度': 'Confidence',
    '版本': 'Version',
    '正在读取节点详情与原文依据…': 'Loading node details and evidence…',
    '滚轮缩放 · 拖拽漫游 · 点击节点查看关联': 'Scroll to zoom · Drag to pan · Click node for links',
    '未分类主题': 'General',
}

CSS = r'''
.memory-view-controls{margin-left:auto;display:flex;gap:12px;align-items:center}
.memory-nebula .memory-view-controls{margin-left:auto}

.memory-presentation{margin-left:0;display:flex;gap:4px;padding:3px;border:1px solid var(--glassline);border-radius:9px;background:var(--cardT)}
.memory-presentation button{display:grid;place-items:center;width:34px;height:32px;padding:7px;border:0;background:transparent;color:var(--muted);border-radius:6px;transition:background-color 160ms cubic-bezier(0.2,0,0,1),color 160ms cubic-bezier(0.2,0,0,1),transform 160ms cubic-bezier(0.22,1,0.36,1)}
.memory-presentation button svg{width:18px;height:18px;fill:none;stroke:currentColor;stroke-width:1.5;stroke-linecap:round;stroke-linejoin:round}
.memory-presentation button[aria-pressed=true]{color:var(--accent);background:var(--accentbg)}
.memory-presentation button:hover{background:var(--rowhover);color:var(--text)}
#memory-galaxy-frame{display:block;width:100%;height:calc(100dvh - 200px);min-height:520px;border:1px solid var(--glassline);border-radius:14px;background:var(--nebula-bg,var(--cardT))}
#memory-galaxy-frame[hidden]{display:none}
.memory-nebula .memory-tabs,.memory-nebula .memory-text-controls,.memory-nebula .memory-export,.memory-nebula #memory-note,.memory-nebula #memory-layout{display:none}

/* ===== Memory Nebula · 3 Theme Families x 2 Modes (crisp, deep, zero muddy fog) ===== */
:root[data-style=prism][data-theme=dark]{--nebula-bg:#090A0F;--nebula-border:rgba(255,255,255,.09);--nebula-hud-bg:rgba(16,17,24,.76);--nebula-hud-bg-strong:rgba(16,17,24,.86);--nebula-hud-border:rgba(255,255,255,.11);--nebula-hud-hl:rgba(255,255,255,.14);--nebula-hud-shadow:0 14px 36px -12px rgba(0,0,0,.78),0 1px 2px rgba(0,0,0,.45);--nebula-chip-bg:rgba(255,255,255,.055);--nebula-chip-hover:rgba(255,255,255,.105)}
:root[data-style=prism][data-theme=warm]{--nebula-bg:#F6F8FC;--nebula-border:rgba(15,23,42,.09);--nebula-hud-bg:rgba(255,255,255,.82);--nebula-hud-bg-strong:rgba(255,255,255,.90);--nebula-hud-border:rgba(15,23,42,.10);--nebula-hud-hl:rgba(255,255,255,.98);--nebula-hud-shadow:0 14px 34px -14px rgba(30,58,138,.18),0 1px 3px rgba(15,23,42,.06);--nebula-chip-bg:rgba(15,23,42,.04);--nebula-chip-hover:rgba(37,99,235,.09)}
:root[data-style=original][data-theme=dark]{--nebula-bg:#0A0C12;--nebula-border:rgba(255,255,255,.10);--nebula-hud-bg:rgba(18,21,29,.78);--nebula-hud-bg-strong:rgba(18,21,29,.88);--nebula-hud-border:rgba(255,255,255,.12);--nebula-hud-hl:rgba(255,255,255,.13);--nebula-hud-shadow:0 14px 36px -12px rgba(5,6,10,.76),0 1px 2px rgba(0,0,0,.4);--nebula-chip-bg:rgba(255,255,255,.055);--nebula-chip-hover:rgba(178,166,255,.14)}
:root[data-style=original][data-theme=warm]{--nebula-bg:#FCFBF8;--nebula-border:rgba(43,37,32,.10);--nebula-hud-bg:rgba(255,253,249,.84);--nebula-hud-bg-strong:rgba(255,253,249,.92);--nebula-hud-border:rgba(43,37,32,.11);--nebula-hud-hl:rgba(255,255,255,.98);--nebula-hud-shadow:0 14px 32px -14px rgba(43,37,32,.16),0 1px 3px rgba(43,37,32,.05);--nebula-chip-bg:rgba(43,37,32,.045);--nebula-chip-hover:rgba(194,65,12,.10)}
:root[data-style=mono][data-theme=dark]{--nebula-bg:#16171B;--nebula-border:#303137;--nebula-hud-bg:rgba(28,29,34,.84);--nebula-hud-bg-strong:rgba(28,29,34,.92);--nebula-hud-border:#3A3B43;--nebula-hud-hl:rgba(255,255,255,.08);--nebula-hud-shadow:0 12px 30px -14px rgba(0,0,0,.62);--nebula-chip-bg:rgba(255,255,255,.05);--nebula-chip-hover:rgba(255,255,255,.09)}
:root[data-style=mono][data-theme=warm]{--nebula-bg:#FFFFFF;--nebula-border:#E4E4EC;--nebula-hud-bg:rgba(255,255,255,.88);--nebula-hud-bg-strong:rgba(255,255,255,.95);--nebula-hud-border:#DDDDE6;--nebula-hud-hl:rgba(255,255,255,1);--nebula-hud-shadow:0 12px 28px -14px rgba(36,36,42,.13),0 1px 2px rgba(36,36,42,.04);--nebula-chip-bg:rgba(36,36,42,.04);--nebula-chip-hover:rgba(110,82,172,.09)}

.memory-nebula-stage{position:relative;width:100%;height:calc(100dvh - 208px);min-height:540px;border-radius:14px;overflow:hidden;background:var(--nebula-bg,var(--cardT));border:1px solid var(--nebula-border,var(--glassline));box-shadow:inset 0 1px 0 var(--nebula-hud-hl,transparent),var(--cardshadow);isolation:isolate;user-select:none;-webkit-user-select:none}
.memory-nebula-stage[hidden]{display:none}
:root[data-style=prism] .memory-nebula-stage::before{content:"";position:absolute;left:28px;right:28px;top:0;height:1.5px;background:var(--prism);opacity:.55;pointer-events:none;z-index:5}
#nebula-canvas{display:block;width:100%;height:100%;cursor:grab;touch-action:none;outline:none}
#nebula-canvas.is-dragging{cursor:grabbing}
#nebula-canvas.is-pointer{cursor:pointer}
#nebula-canvas:focus-visible{box-shadow:inset 0 0 0 2px var(--accent)}

.nebula-hud-top{position:absolute;left:14px;right:14px;top:14px;display:flex;align-items:flex-start;justify-content:space-between;gap:12px;pointer-events:none;z-index:4}
.nebula-clusters{display:flex;flex-wrap:wrap;gap:6px;max-width:min(68%,720px);pointer-events:auto}
.nebula-cluster-pill{display:inline-flex;align-items:center;gap:6px;height:28px;padding:0 10px;border-radius:999px;font-size:11.5px;font-weight:500;line-height:1;color:var(--text);background:var(--nebula-hud-bg);border:1px solid var(--nebula-hud-border);box-shadow:inset 0 1px 0 var(--nebula-hud-hl),0 4px 12px -6px rgba(0,0,0,.22);backdrop-filter:blur(16px) saturate(165%);-webkit-backdrop-filter:blur(16px) saturate(165%);cursor:pointer;transition:transform 160ms cubic-bezier(0.22,1,0.36,1),border-color 160ms cubic-bezier(0.2,0,0,1),background-color 160ms cubic-bezier(0.2,0,0,1),opacity 160ms cubic-bezier(0.2,0,0,1);min-height:0}
.nebula-cluster-pill:hover{transform:translateY(-1px);border-color:color-mix(in srgb,var(--accent) 44%,var(--nebula-hud-border))}
.nebula-cluster-pill.on{border-color:color-mix(in srgb,var(--accent) 60%,var(--nebula-hud-border));background:color-mix(in srgb,var(--accent) 16%,var(--nebula-hud-bg-strong));color:var(--text)}
.nebula-cluster-pill .nc-dot{width:7px;height:7px;border-radius:50%;flex:none;box-shadow:0 0 8px currentColor}
.nebula-cluster-pill .nc-cnt{font-variant-numeric:tabular-nums;opacity:.68;font-size:11px}

.nebula-status{display:inline-flex;align-items:center;gap:8px;padding:6px 12px;border-radius:999px;font-size:11.5px;line-height:1.3;color:var(--muted);background:var(--nebula-hud-bg);border:1px solid var(--nebula-hud-border);box-shadow:inset 0 1px 0 var(--nebula-hud-hl),0 4px 14px -6px rgba(0,0,0,.22);backdrop-filter:blur(16px) saturate(165%);-webkit-backdrop-filter:blur(16px) saturate(165%);font-variant-numeric:tabular-nums;pointer-events:auto;max-width:min(36%,380px);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.nebula-status b{color:var(--text);font-weight:600}
.nebula-status-dot{width:6px;height:6px;border-radius:50%;flex:none;background:var(--accent);box-shadow:0 0 8px color-mix(in srgb,var(--accent) 65%,transparent)}

.nebula-hud-bottom{position:absolute;left:14px;right:14px;bottom:14px;display:flex;align-items:center;justify-content:space-between;gap:12px;pointer-events:none;z-index:4}
.nebula-controls{display:inline-flex;align-items:center;gap:4px;padding:4px;border-radius:11px;background:var(--nebula-hud-bg);border:1px solid var(--nebula-hud-border);box-shadow:inset 0 1px 0 var(--nebula-hud-hl),var(--nebula-hud-shadow);backdrop-filter:blur(18px) saturate(170%);-webkit-backdrop-filter:blur(18px) saturate(170%);pointer-events:auto}
.nebula-controls button{height:28px;min-height:28px;padding:0 10px;border-radius:7px;border:1px solid transparent;background:transparent;color:var(--text);font-size:12px;font-weight:500;cursor:pointer;transition:background-color 150ms cubic-bezier(0.2,0,0,1),border-color 150ms cubic-bezier(0.2,0,0,1),transform 150ms cubic-bezier(0.22,1,0.36,1),color 150ms cubic-bezier(0.2,0,0,1)}
.nebula-controls button:hover{background:var(--nebula-chip-hover)}
.nebula-controls button:active{transform:scale(.96)}
.nebula-controls button[aria-pressed=true]{background:var(--accentbg);color:var(--accent);border-color:color-mix(in srgb,var(--accent) 36%,transparent)}
.nebula-controls .nc-icon{width:28px;padding:0;font-size:15px;font-weight:500;display:grid;place-items:center}
.nebula-controls .nc-sep{width:1px;height:16px;background:var(--nebula-hud-border);margin:0 2px}
.nebula-hint{padding:5px 11px;border-radius:999px;font-size:11px;color:var(--muted);background:var(--nebula-hud-bg);border:1px solid var(--nebula-hud-border);box-shadow:inset 0 1px 0 var(--nebula-hud-hl);backdrop-filter:blur(14px) saturate(160%);-webkit-backdrop-filter:blur(14px) saturate(160%);opacity:.86}

/* Damped frosted hover tooltip */
.nebula-tooltip{position:absolute;left:0;top:0;z-index:6;width:max-content;max-width:296px;padding:10px 13px;border-radius:12px;background:var(--nebula-hud-bg-strong);border:1px solid var(--nebula-hud-border);box-shadow:inset 0 1px 0 var(--nebula-hud-hl),var(--nebula-hud-shadow);backdrop-filter:blur(20px) saturate(180%);-webkit-backdrop-filter:blur(20px) saturate(180%);pointer-events:none;opacity:0;transform:translate3d(-999px,-999px,0) scale(.97);transition:opacity 150ms cubic-bezier(0.2,0,0,1);will-change:transform,opacity}
.nebula-tooltip.show{opacity:1}
.nebula-tooltip .nt-head{display:flex;align-items:center;gap:6px;margin-bottom:5px;font-size:11px;color:var(--muted)}
.nebula-tooltip .nt-dot{width:7px;height:7px;border-radius:50%;flex:none;box-shadow:0 0 8px currentColor}
.nebula-tooltip .nt-cluster{font-weight:550;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:165px}
.nebula-tooltip .nt-deg{margin-left:auto;padding:1px 6px;border-radius:999px;background:var(--nebula-chip-bg);font-variant-numeric:tabular-nums;color:var(--text);font-size:10.5px}
.nebula-tooltip .nt-title{font-size:13px;font-weight:600;line-height:1.35;color:var(--text);margin-bottom:4px;overflow-wrap:anywhere}
.nebula-tooltip .nt-preview{font-size:11.5px;line-height:1.5;color:var(--muted);display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;overflow-wrap:anywhere}
.nebula-tooltip .nt-meta{display:flex;flex-wrap:wrap;gap:8px;margin-top:6px;padding-top:6px;border-top:1px solid var(--nebula-hud-border);font-size:11px;color:var(--muted);font-variant-numeric:tabular-nums}

/* Frosted glass detail sidebar */
.nebula-detail{position:absolute;top:14px;right:14px;bottom:14px;width:min(360px,calc(100% - 28px));z-index:7;display:flex;flex-direction:column;border-radius:14px;background:var(--nebula-hud-bg-strong);border:1px solid var(--nebula-hud-border);box-shadow:inset 0 1px 0 var(--nebula-hud-hl),var(--nebula-hud-shadow);backdrop-filter:blur(24px) saturate(180%);-webkit-backdrop-filter:blur(24px) saturate(180%);overflow:hidden;transform:translate3d(20px,0,0) scale(.985);opacity:0;pointer-events:none;transition:transform 220ms cubic-bezier(0.22,1,0.36,1),opacity 180ms cubic-bezier(0.2,0,0,1);will-change:transform,opacity}
.nebula-detail.open{transform:translate3d(0,0,0) scale(1);opacity:1;pointer-events:auto}
.nebula-detail[hidden]{display:none}
:root[data-style=prism] .nebula-detail::before{content:"";position:absolute;left:22px;right:22px;top:0;height:2px;border-radius:0 0 2px 2px;background:var(--prism);opacity:.78;pointer-events:none}
.nd-head{display:flex;align-items:center;gap:8px;padding:14px 16px 10px;border-bottom:1px solid var(--nebula-hud-border)}
.nd-cluster{display:inline-flex;align-items:center;gap:6px;padding:3px 9px;border-radius:999px;font-size:11.5px;font-weight:550;background:var(--nebula-chip-bg);color:var(--text);min-width:0;max-width:calc(100% - 42px)}
.nd-cluster .nd-dot{width:7px;height:7px;border-radius:50%;flex:none;box-shadow:0 0 8px currentColor}
.nd-cluster span:last-child{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.nd-close{margin-left:auto;width:28px;height:28px;min-height:28px;padding:0;border-radius:8px;border:1px solid transparent;background:transparent;color:var(--muted);font-size:17px;line-height:1;display:grid;place-items:center;cursor:pointer;transition:background-color 150ms cubic-bezier(0.2,0,0,1),color 150ms cubic-bezier(0.2,0,0,1)}
.nd-close:hover{background:var(--nebula-chip-hover);color:var(--text)}
.nd-scroll{flex:1;overflow:auto;overscroll-behavior:contain;padding:14px 16px 16px;display:flex;flex-direction:column;gap:12px}
.nd-title{margin:0;font-size:15.5px;font-weight:620;line-height:1.4;letter-spacing:-.015em;color:var(--text);overflow-wrap:anywhere}
.nd-stats{display:flex;flex-wrap:wrap;gap:6px}
.nd-stat{padding:3px 8px;border-radius:7px;font-size:11px;color:var(--muted);background:var(--nebula-chip-bg);border:1px solid var(--nebula-hud-border);font-variant-numeric:tabular-nums}
.nd-stat b{color:var(--text);font-weight:600}
.nd-text{margin:0;font-size:13px;line-height:1.7;color:var(--text);white-space:pre-wrap;overflow-wrap:anywhere;user-select:text;-webkit-user-select:text}
.nd-note{margin:0;font-size:12px;color:var(--muted)}
.nd-section h4{margin:0 0 8px;font-size:11.5px;font-weight:600;letter-spacing:.03em;color:var(--muted)}
.nd-neighbors{display:flex;flex-wrap:wrap;gap:6px}
.nd-chip{display:inline-flex;align-items:center;gap:6px;max-width:100%;padding:5px 9px;border-radius:8px;font-size:12px;color:var(--text);background:var(--nebula-chip-bg);border:1px solid var(--nebula-hud-border);cursor:pointer;text-align:left;min-height:0;transition:transform 150ms cubic-bezier(0.22,1,0.36,1),background-color 150ms cubic-bezier(0.2,0,0,1),border-color 150ms cubic-bezier(0.2,0,0,1)}
.nd-chip:hover{transform:translateY(-1px);background:var(--nebula-chip-hover);border-color:color-mix(in srgb,var(--accent) 44%,var(--nebula-hud-border))}
.nd-chip .nc-dot{width:6px;height:6px;border-radius:50%;flex:none}
.nd-chip span:last-child{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.nd-evidence details{border-top:1px solid var(--nebula-hud-border);padding-top:10px;font-size:12.5px}
.nd-evidence summary{cursor:pointer;color:var(--accent);font-size:12px;font-weight:500}
.nd-evidence blockquote{margin:8px 0;padding:6px 10px;border-left:2px solid var(--accent);background:var(--nebula-chip-bg);border-radius:0 6px 6px 0;font-size:12px;line-height:1.6;white-space:pre-wrap;overflow-wrap:anywhere;user-select:text;-webkit-user-select:text}
.nd-evidence pre{margin:8px 0 0;padding:8px 10px;border-radius:8px;font-size:11px;max-height:180px;overflow:auto;user-select:text;-webkit-user-select:text}
.nd-actions{display:flex;align-items:center;gap:8px;padding:12px 16px;border-top:1px solid var(--nebula-hud-border);background:color-mix(in srgb,var(--nebula-hud-bg) 70%,transparent)}
.nd-actions button{flex:1;min-height:32px;height:32px;padding:0 10px;border-radius:8px;font-size:12px;font-weight:550;cursor:pointer}

.nebula-empty{position:absolute;inset:0;z-index:3;display:grid;place-items:center;padding:24px;text-align:center}
.nebula-empty[hidden]{display:none}
.nebula-empty-card{max-width:360px;padding:22px 24px;border-radius:14px;background:var(--nebula-hud-bg-strong);border:1px solid var(--nebula-hud-border);box-shadow:inset 0 1px 0 var(--nebula-hud-hl),var(--nebula-hud-shadow);backdrop-filter:blur(18px) saturate(170%);-webkit-backdrop-filter:blur(18px) saturate(170%)}
.nebula-empty-card h4{margin:0 0 8px;font-size:14.5px;font-weight:600;color:var(--text)}
.nebula-empty-card p{margin:0 0 14px;font-size:12.5px;line-height:1.6;color:var(--muted)}
.nebula-legacy-bar{display:flex;align-items:center;justify-content:flex-end;margin-bottom:8px}
.nebula-legacy-bar[hidden]{display:none}

#memory-page{overflow:visible;contain:style}
.memory-toolbar{display:flex;align-items:center;gap:12px;flex-wrap:wrap;margin-bottom:16px}
.memory-toolbar label{display:flex;align-items:center;gap:8px;flex:1;min-width:220px}
#memory-query{min-width:0;flex:1;width:100%;height:36px;background:var(--cardT);border-color:var(--glassline)}
#memory-note{margin:8px 0 16px;min-height:20px;font-size:13px;color:var(--muted)}
#memory-note.memory-error{color:var(--bad)}
.memory-tabs{margin:0;display:flex;gap:6px}
.memory-tabs button{min-height:32px}
.memory-layout{display:grid;grid-template-columns:240px minmax(0,1fr);gap:16px;align-items:start}
.memory-layout.overview{grid-template-columns:minmax(0,1fr)}
.memory-list{position:sticky;top:16px;align-self:start;min-width:0;max-height:65vh;overflow:auto;overscroll-behavior:contain;display:flex;flex-direction:column;gap:4px;padding:8px;background:var(--chip);border:1px solid var(--glassline);border-radius:8px}
.memory-list[hidden]{display:none}
.memory-list button{display:flex;flex-direction:column;align-items:flex-start;gap:4px;flex:none;width:100%;min-height:60px;text-align:left;padding:12px;border-color:transparent;background:transparent}
.memory-list button:hover{background:var(--rowhover)}
.memory-list button.on{background:var(--accentbg);border-color:var(--accentbg);color:var(--accent)}
.memory-list button span{width:100%;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-weight:500}
.memory-list small{color:var(--muted);font-size:12px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:100%}
.memory-reader{min-width:0;font-size:var(--memory-font,16px);line-height:1.85;overflow-wrap:anywhere}
.memory-reader h3{font-size:20px;font-weight:600;line-height:1.5;margin:0 0 16px}
.memory-reader h4{font-size:16px;font-weight:600;margin:0 0 12px}
.memory-text{white-space:pre-wrap;overflow-wrap:anywhere;margin:0}
.memory-entry{margin-bottom:16px;padding:20px}
.memory-entry .memory-meta{font-size:12px;color:var(--muted);margin:16px 0}
.mstatbar{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0 4px}
.mstat{background:var(--chip);border:1px solid var(--glassline);border-radius:8px;padding:6px 12px;font-size:12px;color:var(--muted)}
.mstat b{color:var(--text);font-weight:600;font-variant-numeric:tabular-nums}
.mstat.lapsed{border-color:var(--bad);color:var(--bad)}
.memory-reader details{margin-top:12px;border-top:1px solid var(--line);padding-top:12px;font-size:14px}
.memory-reader summary{cursor:pointer;color:var(--accent);font-size:13px}
.memory-reader blockquote{border-left:2px solid var(--accent);margin:12px 0;padding:8px 16px;color:var(--text)}
.memory-reader pre{white-space:pre-wrap;overflow-wrap:anywhere;background:var(--prebg);color:var(--pretext)}
.memory-topic-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
.memory-topic{display:flex;flex-direction:column;gap:12px;min-height:124px;text-align:left;padding:16px;border-radius:8px}
.memory-topic strong{font-weight:600;color:var(--text);font-size:14px;display:flex;justify-content:space-between;gap:16px}
.memory-topic small{white-space:nowrap;font-weight:400;font-size:12px;color:var(--muted)}
.memory-topic .memory-preview{font-size:13px;color:var(--muted);flex:1}
.memory-topic .memory-arrow{font-size:12px;color:var(--accent)}
.memory-directory{display:flex;flex-direction:column;gap:8px}
.memory-directory button{text-align:left;display:flex;justify-content:space-between;gap:16px;padding:12px;background:var(--chip)}
.memory-path{font-size:12px;color:var(--muted);overflow-wrap:anywhere;margin:0 0 16px}
.memory-empty{padding:24px 0;color:var(--muted)}
.memory-text-controls{display:flex;align-items:center;gap:4px;margin-left:0}
.memory-text-controls button{padding:4px 8px;min-height:32px}
.memory-export{margin:0 0 16px;border:1px solid var(--glassline);border-radius:8px;padding:12px 16px;background:var(--chip)}
.memory-export>summary{cursor:pointer;color:var(--text);font-size:14px}
.memory-export-options{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px;margin-top:16px}
.memory-export-options h3{font-size:14px;margin:0 0 8px}
.memory-export-options p{font-size:13px;color:var(--muted);margin:0 0 12px;line-height:1.6}
.memory-export-actions{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.memory-export-actions select{max-width:100%}
@media(max-width:1100px){.memory-export-options{grid-template-columns:minmax(0,1fr)}}
@media(max-width:1100px){.memory-layout{grid-template-columns:210px minmax(0,1fr)}}
@media(max-width:900px){.memory-layout{grid-template-columns:minmax(0,1fr)}.memory-list{position:static;max-height:220px}.memory-topic-grid{grid-template-columns:minmax(0,1fr)}.nebula-hint{display:none}.nebula-clusters{max-width:100%}.nebula-hud-top{flex-direction:column;align-items:stretch}.nebula-status{max-width:100%}}
@media(prefers-reduced-motion:reduce){.nebula-detail,.nebula-tooltip,.nebula-cluster-pill,.nebula-controls button,.nd-chip{transition:none!important;animation:none!important}}
'''

HTML = r'''
<div class="pagehead" data-view="memory"><h2>记忆</h2><p>按主题查找共享记忆，中文要点、完整正文和原文依据放在一起。</p><div class="sums" id="memory-sums"></div></div>
<section data-view="memory" id="memory-page">
<div class="memory-toolbar"><label for="memory-query">搜索记忆<input type="search" id="memory-query" placeholder="标题、内容、项目或关键词" maxlength="300"></label><button id="memory-live-open" type="button" aria-haspopup="dialog" aria-controls="memory-live-window" aria-expanded="false">实时事件 ↗</button><button id="memory-sync" type="button">更新记忆文档</button><button id="memory-open-folder" type="button">打开文档文件夹</button></div>
<div class="memory-toolbar"><div class="charts memory-tabs" role="tablist" aria-label="记忆阅读方式"><button type="button" data-memory-mode="overview" role="tab" class="on" aria-selected="true">总览</button><button type="button" data-memory-mode="directory" role="tab" aria-selected="false">目录</button><button type="button" data-memory-mode="outline" role="tab" aria-selected="false">大纲</button><button type="button" data-memory-mode="detail" role="tab" aria-selected="false">详细</button></div><div class="memory-view-controls"><div class="memory-presentation" role="group" aria-label="记忆显示模式"><button type="button" data-memory-presentation="text" aria-label="文字模式" title="文字模式" aria-pressed="true"><svg viewBox="0 0 20 20"><path d="M7 5h10M7 10h10M7 15h7"/><circle cx="3" cy="5" r=".7"/><circle cx="3" cy="10" r=".7"/><circle cx="3" cy="15" r=".7"/></svg></button><button type="button" data-memory-presentation="nebula" aria-label="星云模式" title="星云模式" aria-pressed="false"><svg viewBox="0 0 20 20"><ellipse cx="10" cy="10" rx="8" ry="3.8" transform="rotate(-35 10 10)"/><circle cx="10" cy="10" r="2"/><path d="M15.5 2v3M14 3.5h3"/></svg></button></div><div class="memory-text-controls"><button type="button" id="memory-smaller" title="减小文字" aria-label="减小文字">A−</button><button type="button" id="memory-larger" title="增大文字" aria-label="增大文字">A＋</button></div></div></div>
<details class="memory-export"><summary>导出记忆</summary><div class="memory-export-options">
<div><h3>一份完整文档</h3><p>合成一份可阅读文档，并附原始记录；包括已归档和到期内容。</p><div class="memory-export-actions"><select id="memory-export-format" aria-label="全文文件格式"><option value="txt">TXT 文本</option><option value="md">Markdown (.md)</option></select><button type="button" data-memory-export="full">导出全文</button></div></div>
<div><h3>分类文档包</h3><p>按主题保存文档、目录和依据，保留文件夹结构。</p><button type="button" data-memory-export="human">导出分类文档</button></div>
<div><h3>原始记录包</h3><p>保留完整原始记录，适合备份或进一步处理。</p><button type="button" data-memory-export="raw">导出原始版</button></div>
</div><p class="muted" style="font-size:12px;margin:16px 0 0">点击后生成并保存到文档文件夹的“导出”，在访达中显示。</p><p id="memory-export-note" role="status" aria-live="polite" style="margin:8px 0 0;font-size:13px"></p></details>
<p id="memory-note" role="status" aria-live="polite">进入记忆页后读取本地文档。</p>
<div id="memory-nebula-stage" class="memory-nebula-stage" role="region" aria-label="记忆星云" hidden>
  <canvas id="nebula-canvas" tabindex="0" aria-label="记忆星云画布"></canvas>
  <div class="nebula-hud-top">
    <div id="nebula-cluster-bar" class="nebula-clusters" role="group" aria-label="主题簇筛选"></div>
    <div id="nebula-status" class="nebula-status" role="status" aria-live="polite"><span class="nebula-status-dot"></span><span>正在构建记忆星云…</span></div>
  </div>
  <div class="nebula-hud-bottom">
    <div class="nebula-controls" role="group" aria-label="星云视图控制">
      <button type="button" id="nebula-zoom-in" class="nc-icon" aria-label="放大星云" title="放大星云">＋</button>
      <button type="button" id="nebula-zoom-out" class="nc-icon" aria-label="缩小星云" title="缩小星云">−</button>
      <span class="nc-sep" aria-hidden="true"></span>
      <button type="button" id="nebula-fit" aria-label="适应画布" title="适应画布">适应画布</button>
      <button type="button" id="nebula-reset" aria-label="重置焦点" title="重置焦点">重置焦点</button>
      <button type="button" id="nebula-reload" aria-label="重新读取星云" title="重新读取星云">重新读取</button>
      <span class="nc-sep" aria-hidden="true"></span>
      <button type="button" id="nebula-legacy-toggle" aria-label="切换经典星云视图" title="切换经典星云视图" aria-pressed="false">经典视图</button>
    </div>
    <div class="nebula-hint">滚轮缩放 · 拖拽漫游 · 点击节点查看关联</div>
  </div>
  <div id="nebula-tooltip" class="nebula-tooltip" aria-hidden="true"></div>
  <aside id="nebula-detail" class="nebula-detail" role="complementary" aria-label="记忆节点详情" hidden>
    <div class="nd-head">
      <div id="nd-cluster" class="nd-cluster"><span class="nd-dot"></span><span></span></div>
      <button type="button" id="nebula-detail-close" class="nd-close" aria-label="关闭节点详情" title="关闭节点详情">×</button>
    </div>
    <div id="nd-scroll" class="nd-scroll"></div>
    <div class="nd-actions">
      <button type="button" id="nebula-focus-cluster">仅看该主题</button>
      <button type="button" id="nebula-open-text" hidden>在文字模式查看 →</button>
    </div>
  </aside>
  <div id="nebula-empty" class="nebula-empty" hidden>
    <div class="nebula-empty-card">
      <h4 id="nebula-empty-title">暂无可展示的记忆节点</h4>
      <p id="nebula-empty-desc">点击“更新记忆文档”同步记忆，或切换到文字模式查看。</p>
      <button type="button" id="nebula-to-text">切回文字模式</button>
    </div>
  </div>
</div>
<div id="nebula-legacy-bar" class="nebula-legacy-bar" hidden><button type="button" id="nebula-back-native">返回星云画布</button></div>
<iframe id="memory-galaxy-frame" title="记忆星云" sandbox="allow-scripts allow-same-origin" hidden></iframe>
<div class="memory-layout overview" id="memory-layout"><div class="memory-list" id="memory-list" aria-label="记忆列表" hidden></div><div class="memory-reader" id="memory-reader"></div></div>
</section>
'''

JS = r'''
let memoryData=null,memoryMode='overview',memorySelected='',memoryRows=[],memoryLoading=false,memoryStamp='',memoryFont=16;
try{memoryFont=Math.max(14,Math.min(22,Number(localStorage.getItem('cg-memory-font'))||16));}catch(e){}
function memoryQuery(){return $('memory-query').value.trim().toLocaleLowerCase();}
function memoryGroupTitle(g){
 const title=String(g.title||''),labels={rules:'使用与协作约定',preferences:'偏好与其他信息',activity:'工作与验证记录',system:'记忆系统与工具',projects:'项目相关记录'};
 if(Object.prototype.hasOwnProperty.call(labels,g.id)&&title===labels[g.id])return T(title);
 if(String(g.id).startsWith('project:')&&title.startsWith('项目 · '))return T('项目')+' · '+title.slice('项目 · '.length);
 return title;
}
function memoryMatches(e,g){const q=memoryQuery();return !q||[e.title,e.value,e.reading_text,e.key,g.title,memoryGroupTitle(g),g.path].join('\n').toLocaleLowerCase().includes(q);}
function memoryStatus(d){const s=d.sync||{},running=s.status==='running';$('memory-sync').disabled=running;$('memory-sync').textContent=running?T('更新中…'):s.status==='error'?T('重试更新'):T('更新记忆文档');const bad=!!d.error||s.status==='error';$('memory-note').classList.toggle('memory-error',bad);const at=memoryData?new Date(memoryData.generated_at).toLocaleString(LOCALE(),{hour12:false}):'';$('memory-note').textContent=(d.error?T(d.error):'')||(s.message?T(s.message)+(at?' · '+T('文档更新于 ')+at:''):at?(T('本地文档 · 更新于 ')+at+' · '+T('每 30 分钟自动同步')):T('点击“更新记忆文档”生成完整阅读文档。'));}

// ===== World-Class Memory Nebula Engine (60fps, 3 Themes x 2 Modes, Damped Physics & Focus Adjacency) =====
const NEBULA_THEMES={
 'prism:dark':{
  isDark:true,bgInner:'#0E1320',bgOuter:'#090A0F',gridStyle:'stars',gridColor:'rgba(148,179,255,.16)',
  palette:['#5B9BFF','#A984F6','#EB7687','#F4BE58','#4DD6D1','#4CD19A','#818CF8','#F59B65'],
  edgeIdle:'rgba(164,184,224,',edgeDim:'rgba(142,158,192,.055)',rim:'rgba(255,255,255,.78)',
  label:'#F2F4FA',labelBg:'rgba(14,16,24,.82)',labelBorder:'rgba(255,255,255,.14)',clusterLabel:'rgba(214,224,248,.62)',
  haloAlpha:.085,glowScale:3.3,dimNodeAlpha:.15
 },
 'prism:warm':{
  isDark:false,bgInner:'#FFFFFF',bgOuter:'#EEF3FA',gridStyle:'rings',gridColor:'rgba(29,78,216,.055)',
  palette:['#2563EB','#7C3AED','#DB2777','#D97706','#0D9488','#059669','#4F46E5','#EA580C'],
  edgeIdle:'rgba(30,58,138,',edgeDim:'rgba(30,41,59,.065)',rim:'rgba(255,255,255,.94)',
  label:'#0F172A',labelBg:'rgba(255,255,255,.90)',labelBorder:'rgba(15,23,42,.12)',clusterLabel:'rgba(30,41,59,.56)',
  haloAlpha:.06,glowScale:2.9,dimNodeAlpha:.18
 },
 'original:dark':{
  isDark:true,bgInner:'#121422',bgOuter:'#0A0C12',gridStyle:'stars',gridColor:'rgba(178,166,255,.16)',
  palette:['#A799FF','#5EEAD4','#E879F9','#60A5FA','#FBBF24','#FB7185','#34D399','#FDBA74'],
  edgeIdle:'rgba(178,166,255,',edgeDim:'rgba(165,172,198,.055)',rim:'rgba(255,255,255,.76)',
  label:'#E8ECF4',labelBg:'rgba(16,19,28,.82)',labelBorder:'rgba(255,255,255,.14)',clusterLabel:'rgba(216,210,248,.62)',
  haloAlpha:.09,glowScale:3.4,dimNodeAlpha:.15
 },
 'original:warm':{
  isDark:false,bgInner:'#FFFDF9',bgOuter:'#F4EFE6',gridStyle:'rings',gridColor:'rgba(194,65,12,.06)',
  palette:['#C2410C','#B45309','#15803D','#2563EB','#9333EA','#0F766E','#BE185D','#DC2626'],
  edgeIdle:'rgba(120,76,48,',edgeDim:'rgba(68,54,44,.065)',rim:'rgba(255,255,255,.95)',
  label:'#2B2520',labelBg:'rgba(255,253,249,.92)',labelBorder:'rgba(43,37,32,.13)',clusterLabel:'rgba(86,68,54,.58)',
  haloAlpha:.06,glowScale:2.9,dimNodeAlpha:.18
 },
 'mono:dark':{
  isDark:true,bgInner:'#1D1E23',bgOuter:'#16171B',gridStyle:'swiss',gridColor:'rgba(255,255,255,.045)',
  palette:['#B7ACEC','#93C5FD','#6EE7B7','#FCD34D','#FDA4AF','#CBD5E1','#5EEAD4','#C4B5FD'],
  edgeIdle:'rgba(210,212,224,',edgeDim:'rgba(200,204,218,.05)',rim:'rgba(255,255,255,.72)',
  label:'#ECECEF',labelBg:'rgba(26,27,32,.88)',labelBorder:'rgba(255,255,255,.15)',clusterLabel:'rgba(214,216,226,.54)',
  haloAlpha:.055,glowScale:2.7,dimNodeAlpha:.16
 },
 'mono:warm':{
  isDark:false,bgInner:'#FFFFFF',bgOuter:'#F6F6F9',gridStyle:'swiss',gridColor:'rgba(36,36,42,.05)',
  palette:['#6E52AC','#2563EB','#047857','#B45309','#BE123C','#475569','#0F766E','#4338CA'],
  edgeIdle:'rgba(55,55,70,',edgeDim:'rgba(36,36,42,.06)',rim:'rgba(255,255,255,.96)',
  label:'#24242A',labelBg:'rgba(255,255,255,.94)',labelBorder:'rgba(36,36,42,.13)',clusterLabel:'rgba(72,72,86,.56)',
  haloAlpha:.045,glowScale:2.6,dimNodeAlpha:.18
 }
};

function nebulaThemeSpec(style,theme){
 const st=style||(typeof document!=='undefined'&&document.documentElement?.dataset?.style)||'prism';
 const th=theme||(typeof document!=='undefined'&&document.documentElement?.dataset?.theme)||'dark';
 return NEBULA_THEMES[st+':'+th]||NEBULA_THEMES['prism:dark'];
}

function nebulaHash(str){
 let h=2166136261>>>0;
 const s=String(str||'');
 for(let i=0;i<s.length;i++){h^=s.charCodeAt(i);h=Math.imul(h,16777619)>>>0;}
 return h>>>0;
}

function nebulaHexRgba(hex,alpha){
 const h=String(hex||'#5B9BFF').replace('#','');
 const n=parseInt(h.length===3?h.replace(/(.)/g,'$1$1'):h,16);
 const r=(n>>16)&255,g=(n>>8)&255,b=n&255;
 return `rgba(${r},${g},${b},${alpha})`;
}

function nebulaTokens(text){
 const out=new Set();
 const raw=String(text||'').toLocaleLowerCase();
 const words=raw.match(/[a-z0-9_]{3,}|[\u4e00-\u9fff]{2,4}/g)||[];
 for(let i=0;i<words.length&&out.size<18;i++){
  const w=words[i];
  if(w.length>=2&&!/^(the|and|for|with|this|that|from|into|have|been|will|项目|记忆|记录|信息|内容|使用|相关|当前|已经)$/.test(w))out.add(w);
 }
 return out;
}

function nebulaNormalizeGraph(raw,catalog){
 const catalogById=new Map(),catalogByKey=new Map();
 if(catalog&&Array.isArray(catalog.groups)){
  for(const g of catalog.groups){
   const gTitle=typeof memoryGroupTitle==='function'?memoryGroupTitle(g):String(g.title||g.id||'');
   for(const e of (g.entries||[])){
    const enriched={...e,_groupId:g.id,_groupTitle:gTitle};
    if(e.id)catalogById.set(String(e.id),enriched);
    if(e.key)catalogByKey.set(String(e.key),enriched);
   }
  }
 }
 const nodes=[],edges=[],nodeIdxById=new Map();
 const clusterMap=new Map();
 let sourceKind='empty',notice='';
 const ensureCluster=(cid,title)=>{
  const key=String(cid||'general');
  let c=clusterMap.get(key);
  if(!c){
   c={id:key,title:String(title||key),colorIndex:clusterMap.size,count:0,members:[],cx:0,cy:0,radius:72};
   clusterMap.set(key,c);
  }
  return c;
 };

 const hasRawNodes=raw&&Array.isArray(raw.nodes)&&raw.nodes.length>0;
 if(hasRawNodes){
  sourceKind='galaxy';
  notice=String(raw.snapshot_notice||'');
  const entityTitle=new Map();
  for(const ent of (Array.isArray(raw.entities)?raw.entities:[])){
   if(!ent||typeof ent!=='object')continue;
   const eid=String(ent.id??ent.entity_id??ent.name??'');
   if(eid)entityTitle.set(eid,String(ent.label||ent.title||ent.name||eid));
  }
  for(let i=0;i<raw.nodes.length;i++){
   const rn=raw.nodes[i];
   if(!rn||typeof rn!=='object')continue;
   const id=String(rn.id??rn.event_id??rn.key??('n-'+i));
   if(nodeIdxById.has(id))continue;
   const cat=catalogById.get(id)||(rn.key?catalogByKey.get(String(rn.key)):null);
   const firstEnt=Array.isArray(rn.entities)&&rn.entities.length?rn.entities[0]:null;
   const firstEntId=firstEnt&&typeof firstEnt==='object'?(firstEnt.id??firstEnt.entity_id??firstEnt.name):firstEnt;
   const rawCid=rn.cluster_id??rn.cluster??rn.group_id??rn.group??rn.topic??rn.category??rn.scope_id??rn.entity_id??firstEntId??cat?._groupId??rn.kind??rn.memory_type??'general';
   const rawCtitle=rn.cluster_title??rn.cluster_label??rn.group_title??rn.topic_title??(firstEnt&&typeof firstEnt==='object'?(firstEnt.label||firstEnt.title||firstEnt.name):null)??entityTitle.get(String(rawCid))??cat?._groupTitle??(String(rawCid)==='general'?(typeof T==='function'?T('未分类主题'):'未分类主题'):String(rawCid));
   const cluster=ensureCluster(rawCid,rawCtitle);
   const weightRaw=Number(rn.weight??rn.importance??cat?.weight??0.55);
   const weight=Number.isFinite(weightRaw)?Math.max(0.15,Math.min(1.0,weightRaw)):0.55;
   const confRaw=rn.confidence??cat?.confidence;
   const confidence=confRaw!=null&&Number.isFinite(Number(confRaw))?Math.max(0,Math.min(1,Number(confRaw))):null;
   const title=String(rn.title||rn.label||rn.name||cat?.title||rn.key||id);
   const body=String(rn.reading_text||rn.value||rn.summary||rn.text||cat?.reading_text||cat?.value||'');
   const preview=body.replace(/\s+/g,' ').trim().slice(0,140);
   const rx=Number(rn.x),ry=Number(rn.y);
   const idx=nodes.length;
   const node={
    idx,id,title,preview,body,
    key:String(rn.key||cat?.key||''),
    kind:String(rn.kind||rn.memory_type||cat?.kind||''),
    clusterId:cluster.id,clusterTitle:cluster.title,clusterColorIdx:cluster.colorIndex,
    weight,confidence,version:rn.version??cat?.version??null,
    recorded_at:rn.recorded_at||rn.updated_at||rn.created_at||rn.ts||cat?.recorded_at||'',
    quotes:Array.isArray(cat?.quotes)?cat.quotes:[],
    raw:cat?.raw||'',
    catalogId:cat?.id||'',
    hasCoords:Number.isFinite(rx)&&Number.isFinite(ry),
    x:Number.isFinite(rx)?rx:0,
    y:Number.isFinite(ry)?ry:0,
    r:4.4+weight*5.2,
    searchText:(title+'\n'+body+'\n'+cluster.title+'\n'+(rn.key||'')).toLocaleLowerCase()
   };
   nodes.push(node);
   nodeIdxById.set(id,idx);
   cluster.count++;
   cluster.members.push(idx);
  }
  const seenEdge=new Map();
  for(const re of (Array.isArray(raw.edges)?raw.edges:[])){
   if(!re||typeof re!=='object')continue;
   const aId=String(re.source??re.source_id??re.from??re.from_id??re.src??re.a??'');
   const bId=String(re.target??re.target_id??re.to??re.to_id??re.dst??re.b??'');
   const a=nodeIdxById.get(aId),b=nodeIdxById.get(bId);
   if(a==null||b==null||a===b)continue;
   const lo=a<b?a:b,hi=a<b?b:a;
   const eKey=lo+':'+hi;
   const wRaw=Number(re.weight??re.strength??re.score??0.5);
   const w=Number.isFinite(wRaw)?Math.max(0.15,Math.min(1,wRaw)):0.5;
   const prev=seenEdge.get(eKey);
   if(prev!=null){
    if(w>edges[prev].weight)edges[prev].weight=w;
    continue;
   }
   seenEdge.set(eKey,edges.length);
   edges.push({a:lo,b:hi,weight:w,kind:String(re.kind||re.type||re.relation||re.label||''),cross:nodes[lo].clusterId!==nodes[hi].clusterId});
  }
 }else if(catalog&&Array.isArray(catalog.groups)&&catalog.groups.length){
  sourceKind='catalog';
  const tokenBuckets=new Map();
  for(const g of catalog.groups){
   const gTitle=typeof memoryGroupTitle==='function'?memoryGroupTitle(g):String(g.title||g.id||'');
   const entries=Array.isArray(g.entries)?g.entries:[];
   if(!entries.length)continue;
   const cluster=ensureCluster(g.id,gTitle);
   const sorted=entries.slice().sort((a,b)=>(Number(b.weight??0.5)-Number(a.weight??0.5)));
   for(const e of sorted){
    const id=String(e.id||e.key||('c-'+nodes.length));
    if(nodeIdxById.has(id))continue;
    const weightRaw=Number(e.weight??0.55);
    const weight=Number.isFinite(weightRaw)?Math.max(0.15,Math.min(1.0,weightRaw)):0.55;
    const confRaw=e.confidence;
    const confidence=confRaw!=null&&Number.isFinite(Number(confRaw))?Math.max(0,Math.min(1,Number(confRaw))):null;
    const title=String(e.title||e.key||id);
    const body=String(e.reading_text||e.value||'');
    const preview=body.replace(/\s+/g,' ').trim().slice(0,140);
    const idx=nodes.length;
    nodes.push({
     idx,id,title,preview,body,
     key:String(e.key||''),kind:String(e.kind||''),
     clusterId:cluster.id,clusterTitle:cluster.title,clusterColorIdx:cluster.colorIndex,
     weight,confidence,version:e.version??null,recorded_at:e.recorded_at||'',
     quotes:Array.isArray(e.quotes)?e.quotes:[],raw:e.raw||'',catalogId:id,
     hasCoords:false,x:0,y:0,r:4.4+weight*5.2,
     searchText:(title+'\n'+body+'\n'+cluster.title+'\n'+(e.key||'')).toLocaleLowerCase()
    });
    nodeIdxById.set(id,idx);
    cluster.count++;
    cluster.members.push(idx);
    for(const tok of nebulaTokens(title+' '+(e.key||''))){
     let list=tokenBuckets.get(tok);
     if(!list){list=[];tokenBuckets.set(tok,list);}
     if(list.length<12)list.push(idx);
    }
   }
  }
  const seenEdge=new Set();
  const addEdge=(a,b,weight,kind)=>{
   if(a===b)return;
   const lo=a<b?a:b,hi=a<b?b:a;
   const k=lo+':'+hi;
   if(seenEdge.has(k))return;
   seenEdge.add(k);
   edges.push({a:lo,b:hi,weight,kind,cross:nodes[lo].clusterId!==nodes[hi].clusterId});
  };
  for(const c of clusterMap.values()){
   const m=c.members;
   if(m.length<2)continue;
   const hub=m[0];
   const spokeLimit=Math.min(m.length,18);
   for(let i=1;i<m.length;i++){
    if(i<spokeLimit)addEdge(hub,m[i],0.45+nodes[m[i]].weight*0.42,'cluster');
    if(i>1)addEdge(m[i-1],m[i],0.28+Math.min(nodes[m[i-1]].weight,nodes[m[i]].weight)*0.32,'ring');
    if(i>=spokeLimit)addEdge(m[i%spokeLimit],m[i],0.32,'branch');
   }
  }
  const crossCount=new Int32Array(nodes.length);
  for(const list of tokenBuckets.values()){
   if(list.length<2||list.length>10)continue;
   for(let i=0;i<list.length;i++){
    for(let j=i+1;j<list.length;j++){
     const a=list[i],b=list[j];
     if(nodes[a].clusterId===nodes[b].clusterId)continue;
     if(crossCount[a]>=2||crossCount[b]>=2)continue;
     addEdge(a,b,0.52,'semantic');
     crossCount[a]++;crossCount[b]++;
    }
   }
  }
 }

 const clusters=[...clusterMap.values()].sort((a,b)=>b.count-a.count);
 clusters.forEach((c,i)=>{c.colorIndex=i;for(const idx of c.members)nodes[idx].clusterColorIdx=i;});
 const adjacency=Array.from({length:nodes.length},()=>[]);
 const incidentEdges=Array.from({length:nodes.length},()=>[]);
 for(let ei=0;ei<edges.length;ei++){
  const e=edges[ei];
  adjacency[e.a].push(e.b);
  adjacency[e.b].push(e.a);
  incidentEdges[e.a].push(ei);
  incidentEdges[e.b].push(ei);
 }
 return nebulaLayoutGraph({nodes,edges,clusters,adjacency,incidentEdges,nodeIdxById,sourceKind,notice});
}

function nebulaLayoutGraph(graph){
 const {nodes,clusters}=graph;
 if(!nodes.length){graph.bounds={minX:-200,maxX:200,minY:-200,maxY:200};return graph;}
 let coordCount=0,minX=Infinity,maxX=-Infinity,minY=Infinity,maxY=-Infinity;
 for(const n of nodes){
  if(n.hasCoords){coordCount++;if(n.x<minX)minX=n.x;if(n.x>maxX)maxX=n.x;if(n.y<minY)minY=n.y;if(n.y>maxY)maxY=n.y;}
 }
 const useProvided=coordCount===nodes.length&&(maxX-minX>1e-3||maxY-minY>1e-3);
 if(useProvided){
  const span=Math.max(maxX-minX,maxY-minY,1);
  const cx=(minX+maxX)/2,cy=(minY+maxY)/2;
  const targetSpan=Math.max(520,Math.min(1800,Math.sqrt(nodes.length)*78));
  const s=targetSpan/span;
  for(const n of nodes){n.x=(n.x-cx)*s;n.y=(n.y-cy)*s;}
 }else{
  const golden=2.399963229728653;
  const clusterGap=Math.max(150,Math.min(270,130+Math.sqrt(nodes.length)*8));
  for(let ci=0;ci<clusters.length;ci++){
   const c=clusters[ci];
   const angle=ci*golden+(nebulaHash(c.id)%360)*0.001;
   const dist=ci===0?0:clusterGap*Math.sqrt(ci+0.45);
   c.cx=Math.cos(angle)*dist;
   c.cy=Math.sin(angle)*dist;
   const m=c.members;
   const spread=Math.max(26,Math.min(44,24+Math.sqrt(m.length)*1.4));
   for(let k=0;k<m.length;k++){
    const n=nodes[m[k]];
    if(k===0){n.x=c.cx;n.y=c.cy;continue;}
    const a=k*golden+(nebulaHash(n.id)%628)*0.001;
    const r=spread*Math.sqrt(k+0.35);
    n.x=c.cx+Math.cos(a)*r;
    n.y=c.cy+Math.sin(a)*r;
   }
  }
  // Fast bounded spatial-bucket de-overlap pass (keeps O(N) even at 2000+ nodes)
  const cell=34;
  for(let pass=0;pass<2;pass++){
   const grid=new Map();
   for(let i=0;i<nodes.length;i++){
    const n=nodes[i],gx=Math.floor(n.x/cell),gy=Math.floor(n.y/cell);
    const key=(gx+32768)*65536+(gy+32768);
    let b=grid.get(key);if(!b){b=[];grid.set(key,b);}b.push(i);
   }
   for(let i=0;i<nodes.length;i++){
    const a=nodes[i],gx=Math.floor(a.x/cell),gy=Math.floor(a.y/cell);
    for(let dx=-1;dx<=1;dx++){
     for(let dy=-1;dy<=1;dy++){
      const bucket=grid.get((gx+dx+32768)*65536+(gy+dy+32768));
      if(!bucket)continue;
      for(let bi=0;bi<bucket.length;bi++){
       const j=bucket[bi];if(j<=i)continue;
       const b=nodes[j];
       const vx=b.x-a.x,vy=b.y-a.y;
       const minD=a.r+b.r+12;
       const d2=vx*vx+vy*vy;
       if(d2<minD*minD){
        const d=Math.sqrt(d2)||0.01,push=(minD-d)*0.42;
        const ux=vx/d,uy=vy/d;
        a.x-=ux*push;a.y-=uy*push;b.x+=ux*push;b.y+=uy*push;
       }
      }
     }
    }
   }
  }
 }
 let bx0=Infinity,bx1=-Infinity,by0=Infinity,by1=-Infinity;
 for(const c of clusters){
  let sx=0,sy=0;
  for(const idx of c.members){sx+=nodes[idx].x;sy+=nodes[idx].y;}
  c.cx=c.members.length?sx/c.members.length:0;
  c.cy=c.members.length?sy/c.members.length:0;
  let maxR=44;
  for(const idx of c.members){
   const d=Math.hypot(nodes[idx].x-c.cx,nodes[idx].y-c.cy)+nodes[idx].r+24;
   if(d>maxR)maxR=d;
  }
  c.radius=Math.min(maxR,340);
 }
 for(const n of nodes){
  if(n.x-n.r<bx0)bx0=n.x-n.r;if(n.x+n.r>bx1)bx1=n.x+n.r;
  if(n.y-n.r<by0)by0=n.y-n.r;if(n.y+n.r>by1)by1=n.y+n.r;
 }
 graph.bounds={minX:bx0,maxX:bx1,minY:by0,maxY:by1};
 return graph;
}

function nebulaSpatialIndex(nodes,cellSize=56){
 const buckets=new Map();
 for(let i=0;i<nodes.length;i++){
  const n=nodes[i],gx=Math.floor(n.x/cellSize),gy=Math.floor(n.y/cellSize);
  const k=(gx+32768)*65536+(gy+32768);
  let arr=buckets.get(k);if(!arr){arr=[];buckets.set(k,arr);}
  arr.push(i);
 }
 return {
  cellSize,
  hitTest(wx,wy,scale,visibleCluster){
   const gx=Math.floor(wx/cellSize),gy=Math.floor(wy/cellSize);
   const pad=Math.max(8,14/Math.max(scale,0.25));
   let best=-1,bestScore=Infinity;
   for(let dx=-1;dx<=1;dx++){
    for(let dy=-1;dy<=1;dy++){
     const arr=buckets.get((gx+dx+32768)*65536+(gy+dy+32768));
     if(!arr)continue;
     for(let i=0;i<arr.length;i++){
      const idx=arr[i],n=nodes[idx];
      if(visibleCluster&&n.clusterId!==visibleCluster)continue;
      const dist=Math.hypot(n.x-wx,n.y-wy);
      const hitR=n.r+pad;
      if(dist<=hitR&&dist<bestScore){bestScore=dist;best=idx;}
     }
    }
   }
   return best;
  }
 };
}

function nebulaStepCamera(cam,dt,reducedMotion){
 const clampDt=Math.min(Math.max(dt,0.001),0.05);
 if(!cam.dragging){
  if(reducedMotion){
   cam.vx=0;cam.vy=0;cam.x=cam.tx;cam.y=cam.ty;cam.scale=cam.tScale;
   return true;
  }
  const speed=Math.hypot(cam.vx,cam.vy);
  if(speed>3){
   cam.tx+=cam.vx*clampDt;
   cam.ty+=cam.vy*clampDt;
   const decay=Math.exp(-clampDt*7.5);
   cam.vx*=decay;cam.vy*=decay;
  }else{cam.vx=0;cam.vy=0;}
  const k=1-Math.exp(-clampDt*15.5);
  cam.x+=(cam.tx-cam.x)*k;
  cam.y+=(cam.ty-cam.y)*k;
  cam.scale+=(cam.tScale-cam.scale)*k;
 }else{
  cam.x=cam.tx;cam.y=cam.ty;
  const k=reducedMotion?1:(1-Math.exp(-clampDt*18));
  cam.scale+=(cam.tScale-cam.scale)*k;
 }
 const settled=!cam.dragging&&Math.abs(cam.tx-cam.x)<0.08&&Math.abs(cam.ty-cam.y)<0.08&&Math.abs(cam.tScale-cam.scale)<0.0004&&Math.hypot(cam.vx,cam.vy)<3;
 if(settled){cam.x=cam.tx;cam.y=cam.ty;cam.scale=cam.tScale;cam.vx=0;cam.vy=0;}
 return settled;
}

function nebulaZoomAt(cam,screenX,screenY,viewW,viewH,factor,reducedMotion){
 const nextScale=Math.max(0.22,Math.min(5.5,cam.tScale*factor));
 if(Math.abs(nextScale-cam.tScale)<1e-6)return;
 const wx=(screenX-viewW*0.5-cam.tx)/cam.tScale;
 const wy=(screenY-viewH*0.5-cam.ty)/cam.tScale;
 cam.tScale=nextScale;
 cam.tx=screenX-viewW*0.5-wx*nextScale;
 cam.ty=screenY-viewH*0.5-wy*nextScale;
 cam.vx=0;cam.vy=0;
 if(reducedMotion){cam.scale=cam.tScale;cam.x=cam.tx;cam.y=cam.ty;}
}

function nebulaComputeFocusTargets(graph,focusIdx,clusterFilter,searchSet,outTargets){
 const n=graph.nodes.length;
 if(focusIdx>=0&&focusIdx<n){
  outTargets.fill(0);
  outTargets[focusIdx]=1.0;
  const adj=graph.adjacency[focusIdx]||[];
  for(let i=0;i<adj.length;i++)outTargets[adj[i]]=0.86;
  return true;
 }
 if(searchSet&&searchSet.size>0){
  for(let i=0;i<n;i++)outTargets[i]=searchSet.has(graph.nodes[i].id)?0.94:0.08;
  return true;
 }
 if(clusterFilter){
  for(let i=0;i<n;i++)outTargets[i]=graph.nodes[i].clusterId===clusterFilter?0.92:0.08;
  return true;
 }
 outTargets.fill(0.56);
 return false;
}

function createMemoryNebula(){
 const stage=$('memory-nebula-stage'),canvas=$('nebula-canvas'),tooltip=$('nebula-tooltip'),detailEl=$('nebula-detail'),detailScroll=$('nd-scroll');
 if(!stage||!canvas)return null;
 const ctx=canvas.getContext('2d');
 let graph=nebulaNormalizeGraph(null,null);
 let spatial=nebulaSpatialIndex([]);
 let viewW=800,viewH=560,dpr=1;
 let cam={x:0,y:0,scale:1,tx:0,ty:0,tScale:1,vx:0,vy:0,dragging:false};
 let hoverIdx=-1,selectedIdx=-1,clusterFilter='',queryText='',serverSearchIds=null;
 let focusBlend=0,focusCurr=new Float32Array(0),focusTarget=new Float32Array(0);
 let screenX=new Float32Array(0),screenY=new Float32Array(0),screenR=new Float32Array(0);
 let nodesByWeight=new Int32Array(0),cachedFocusIdx=-2,cachedAdjSet=null,cachedIncidentSet=null;
 let rafId=0,lastTs=0,pulsePhase=0,active=false,loaded=false,loadSeq=0,detailSeq=0,searchTimer=0;
 const detailCache=new Map();
 let tipState={tx:0,ty:0,x:0,y:0,visible:false,nodeIdx:-1,snapped:false};
 let themeKey='',themeSpec=nebulaThemeSpec(),glowSprites=[],bgStars=[];
 let dragStart={x:0,y:0,camTx:0,camTy:0,moved:false,lastX:0,lastY:0,lastT:0};
 const reduceMQ=typeof matchMedia==='function'?matchMedia('(prefers-reduced-motion: reduce)'):{matches:false};
 const isReduced=()=>!!reduceMQ.matches;

 function buildBgStars(){
  bgStars=[];
  let s=1337;
  const rnd=()=>{s=(Math.imul(s,1664525)+1013904223)>>>0;return s/4294967296;};
  for(let i=0;i<90;i++)bgStars.push({rx:rnd(),ry:rnd(),r:0.55+rnd()*1.15,a:0.10+rnd()*0.26});
 }
 buildBgStars();

 function rebuildSprites(){
  const spec=nebulaThemeSpec();
  const key=(document.documentElement?.dataset?.style||'prism')+':'+(document.documentElement?.dataset?.theme||'dark');
  if(key===themeKey&&glowSprites.length)return;
  themeKey=key;themeSpec=spec;glowSprites=[];
  for(let i=0;i<spec.palette.length;i++){
   const c=document.createElement('canvas');
   c.width=64;c.height=64;
   const g=c.getContext('2d');
   const grad=g.createRadialGradient(32,32,0,32,32,32);
   if(spec.isDark){
    grad.addColorStop(0,nebulaHexRgba(spec.palette[i],0.56));
    grad.addColorStop(0.28,nebulaHexRgba(spec.palette[i],0.22));
    grad.addColorStop(0.62,nebulaHexRgba(spec.palette[i],0.05));
    grad.addColorStop(1,nebulaHexRgba(spec.palette[i],0));
   }else{
    grad.addColorStop(0,nebulaHexRgba(spec.palette[i],0.26));
    grad.addColorStop(0.36,nebulaHexRgba(spec.palette[i],0.11));
    grad.addColorStop(0.70,nebulaHexRgba(spec.palette[i],0.02));
    grad.addColorStop(1,nebulaHexRgba(spec.palette[i],0));
   }
   g.fillStyle=grad;g.fillRect(0,0,64,64);
   glowSprites.push(c);
  }
 }

 function wake(){
  if(!active)return;
  if(!rafId){lastTs=0;rafId=requestAnimationFrame(frame);}
 }

 function resize(){
  const rect=stage.getBoundingClientRect();
  if(!rect.width||!rect.height)return;
  viewW=Math.max(240,Math.round(rect.width));
  viewH=Math.max(240,Math.round(rect.height));
  dpr=Math.min(window.devicePixelRatio||1,2);
  canvas.width=Math.round(viewW*dpr);
  canvas.height=Math.round(viewH*dpr);
  canvas.style.width=viewW+'px';
  canvas.style.height=viewH+'px';
  rebuildSprites();
  wake();
 }

 function activeSearchSet(){
  if(!queryText)return null;
  const set=new Set();
  for(let i=0;i<graph.nodes.length;i++){
   if(graph.nodes[i].searchText.includes(queryText))set.add(graph.nodes[i].id);
  }
  if(serverSearchIds)for(const id of serverSearchIds)set.add(id);
  return set;
 }

 function syncFocusTargets(){
  const focusIdx=hoverIdx>=0?hoverIdx:selectedIdx;
  nebulaComputeFocusTargets(graph,focusIdx,clusterFilter,activeSearchSet(),focusTarget);
  if(isReduced())focusCurr.set(focusTarget);
  wake();
 }

 function fitView(instant=false,clusterId=''){
  if(!graph.nodes.length)return;
  let x0=Infinity,x1=-Infinity,y0=Infinity,y1=-Infinity;
  for(const n of graph.nodes){
   if(clusterId&&n.clusterId!==clusterId)continue;
   if(n.x-n.r<x0)x0=n.x-n.r;if(n.x+n.r>x1)x1=n.x+n.r;
   if(n.y-n.r<y0)y0=n.y-n.r;if(n.y+n.r>y1)y1=n.y+n.r;
  }
  if(!Number.isFinite(x0)){x0=graph.bounds.minX;x1=graph.bounds.maxX;y0=graph.bounds.minY;y1=graph.bounds.maxY;}
  const padX=detailEl.classList.contains('open')?Math.min(viewW*0.36,380):80;
  const usableW=Math.max(180,viewW-padX-60);
  const usableH=Math.max(180,viewH-130);
  const bw=Math.max(x1-x0,90),bh=Math.max(y1-y0,90);
  const s=Math.max(0.28,Math.min(2.2,Math.min(usableW/bw,usableH/bh)*0.86));
  const cx=(x0+x1)/2,cy=(y0+y1)/2;
  const shiftX=detailEl.classList.contains('open')?-Math.min(viewW*0.16,170):0;
  cam.tScale=s;cam.tx=-cx*s+shiftX;cam.ty=-cy*s;cam.vx=0;cam.vy=0;
  if(instant||isReduced()){cam.scale=cam.tScale;cam.x=cam.tx;cam.y=cam.ty;}
  wake();
 }

 function flyToNode(idx,zoomMin=1.25){
  if(idx<0||idx>=graph.nodes.length)return;
  const n=graph.nodes[idx];
  const s=Math.max(cam.tScale,zoomMin);
  const shiftX=detailEl.classList.contains('open')?-Math.min(viewW*0.16,170):0;
  cam.tScale=Math.min(3.2,s);
  cam.tx=-n.x*cam.tScale+shiftX;
  cam.ty=-n.y*cam.tScale;
  cam.vx=0;cam.vy=0;
  if(isReduced()){cam.scale=cam.tScale;cam.x=cam.tx;cam.y=cam.ty;}
  wake();
 }

 function renderClusterBar(){
  const bar=$('nebula-cluster-bar');
  if(!bar)return;
  const spec=nebulaThemeSpec();
  const top=graph.clusters.slice(0,9);
  let html=`<button type="button" class="nebula-cluster-pill${clusterFilter?'':' on'}" data-nc=""><span>${esc(T('全部主题'))}</span><span class="nc-cnt">${num(graph.nodes.length)}</span></button>`;
  for(const c of top){
   const col=spec.palette[c.colorIndex%spec.palette.length];
   const on=clusterFilter===c.id?' on':'';
   html+=`<button type="button" class="nebula-cluster-pill${on}" data-nc="${esc(c.id)}" title="${esc(c.title)}"><span class="nc-dot" style="background:${col};color:${col}"></span><span>${esc(c.title)}</span><span class="nc-cnt">${num(c.count)}</span></button>`;
  }
  bar.innerHTML=html;
 }

 function updateStatus(customText=''){
  const el=$('nebula-status');
  if(!el)return;
  if(customText){el.innerHTML=`<span class="nebula-status-dot"></span><span>${esc(customText)}</span>`;return;}
  const srcLabel=graph.sourceKind==='galaxy'?T('星云图谱'):T('目录星图');
  const matchSet=activeSearchSet();
  const extra=matchSet?` · ${T('匹配')} <b>${num(matchSet.size)}</b>`:(graph.notice?` · ${esc(graph.notice)}`:'');
  el.innerHTML=`<span class="nebula-status-dot"></span><span><b>${num(graph.nodes.length)}</b>${esc(T('个节点'))} · <b>${num(graph.edges.length)}</b>${esc(T('条关联'))} · ${esc(srcLabel)}${extra}</span>`;
 }

 function updateTooltip(idx,px,py){
  if(!tooltip)return;
  if(idx<0||idx>=graph.nodes.length||cam.dragging){
   tipState.visible=false;tipState.nodeIdx=-1;tooltip.classList.remove('show');tooltip.setAttribute('aria-hidden','true');
   return;
  }
  if(tipState.nodeIdx!==idx){
   const n=graph.nodes[idx];
   const col=themeSpec.palette[n.clusterColorIdx%themeSpec.palette.length];
   const deg=(graph.adjacency[idx]||[]).length;
   const meta=[];
   meta.push(`${T('权重')} ${n.weight.toFixed(2)}`);
   if(n.confidence!=null)meta.push(`${T('置信度')} ${n.confidence.toFixed(2)}`);
   if(n.version!=null)meta.push(`v${n.version}`);
   tooltip.innerHTML=`<div class="nt-head"><span class="nt-dot" style="background:${col};color:${col}"></span><span class="nt-cluster">${esc(n.clusterTitle)}</span><span class="nt-deg">${num(deg)}${esc(T('条关联'))}</span></div><div class="nt-title">${esc(n.title)}</div>${n.preview?`<div class="nt-preview">${esc(n.preview)}</div>`:''}<div class="nt-meta">${meta.map(m=>`<span>${esc(m)}</span>`).join('')}</div>`;
   tipState.nodeIdx=idx;
  }
  const tw=tooltip.offsetWidth||250,th=tooltip.offsetHeight||104;
  let tx=px+16,ty=py-18;
  if(tx+tw>viewW-14)tx=Math.max(14,px-tw-16);
  if(ty+th>viewH-14)ty=Math.max(14,viewH-th-14);
  if(ty<14)ty=14;
  tipState.tx=tx;tipState.ty=ty;
  if(!tipState.visible||isReduced()){tipState.x=tx;tipState.y=ty;tipState.snapped=true;}
  tipState.visible=true;
  tooltip.classList.add('show');
  tooltip.setAttribute('aria-hidden','false');
  tooltip.style.transform=`translate3d(${tipState.x.toFixed(1)}px,${tipState.y.toFixed(1)}px,0)`;
  wake();
 }

 function renderDetailContent(node,extra){
  const col=themeSpec.palette[node.clusterColorIdx%themeSpec.palette.length];
  const badge=$('nd-cluster');
  if(badge)badge.innerHTML=`<span class="nd-dot" style="background:${col};color:${col}"></span><span>${esc(node.clusterTitle)}</span>`;
  const ev=extra?.event||null;
  const evIr=ev?.ir||ev||{};
  const bodyText=String(evIr.reading_text||evIr.value||ev?.summary||node.body||T('这条记录没有正文，可展开查看原始记录。'));
  const recorded=ev?.recorded_at||node.recorded_at;
  const ver=ev?.version??node.version;
  const stats=[];
  stats.push(`<span class="nd-stat">${esc(T('权重'))} <b>${node.weight.toFixed(2)}</b></span>`);
  if(node.confidence!=null)stats.push(`<span class="nd-stat">${esc(T('置信度'))} <b>${node.confidence.toFixed(2)}</b></span>`);
  if(ver!=null)stats.push(`<span class="nd-stat">${esc(T('版本'))} <b>v${esc(ver)}</b></span>`);
  if(recorded){const d=new Date(recorded);if(!isNaN(d))stats.push(`<span class="nd-stat">${esc(d.toLocaleDateString(LOCALE()))}</span>`);}
  const adj=graph.adjacency[node.idx]||[];
  const neighborHtml=adj.length?adj.slice(0,24).map(ni=>{
   const nb=graph.nodes[ni],nc=themeSpec.palette[nb.clusterColorIdx%themeSpec.palette.length];
   return `<button type="button" class="nd-chip" data-nd-node="${ni}" title="${esc(nb.title)}"><span class="nc-dot" style="background:${nc}"></span><span>${esc(nb.title)}</span></button>`;
  }).join(''):`<p class="nd-note">${esc(T('暂无直接关联节点'))}</p>`;
  const quotes=[];
  if(Array.isArray(extra?.evidence)){
   for(const item of extra.evidence){
    const txt=typeof item==='string'?item:String(item?.quote||item?.text||item?.content||item?.excerpt||'');
    if(txt.trim())quotes.push(txt.trim());
   }
  }
  for(const q of (node.quotes||[])){if(q&&!quotes.includes(q))quotes.push(q);}
  let evHtml='';
  if(extra?.loading)evHtml=`<p class="nd-note">${esc(T('正在读取节点详情与原文依据…'))}</p>`;
  if(quotes.length)evHtml+=`<div class="nd-evidence"><details open><summary>${esc(T('原文依据（'))}${quotes.length}${esc(T(' 段）'))}</summary>${quotes.map(q=>`<blockquote>${esc(q)}</blockquote>`).join('')}</details></div>`;
  const rawStr=ev?JSON.stringify(ev,null,2):node.raw;
  if(rawStr)evHtml+=`<div class="nd-evidence"><details><summary>${esc(T('原始记录（凭据已隐藏）'))}</summary><pre>${esc(rawStr)}</pre></details></div>`;
  detailScroll.innerHTML=`<h3 class="nd-title">${esc(node.title)}</h3><div class="nd-stats">${stats.join('')}</div><p class="nd-text">${esc(bodyText)}</p><div class="nd-section"><h4>${esc(T('直接关联'))} (${num(adj.length)})</h4><div class="nd-neighbors">${neighborHtml}</div></div>${evHtml}`;
  const openBtn=$('nebula-open-text');
  if(openBtn)openBtn.hidden=!node.catalogId;
  const focusBtn=$('nebula-focus-cluster');
  if(focusBtn)focusBtn.textContent=clusterFilter===node.clusterId?T('显示全部主题'):T('仅看该主题');
 }

 async function selectNode(idx,fly=true){
  if(idx<0||idx>=graph.nodes.length){
   selectedIdx=-1;
   detailEl.classList.remove('open');
   if(isReduced())detailEl.hidden=true;else setTimeout(()=>{if(selectedIdx<0)detailEl.hidden=true;},220);
   syncFocusTargets();
   return;
  }
  selectedIdx=idx;
  const node=graph.nodes[idx];
  detailEl.hidden=false;
  requestAnimationFrame(()=>detailEl.classList.add('open'));
  const cached=detailCache.get(node.id);
  renderDetailContent(node,cached||(graph.sourceKind==='galaxy'?{loading:true}:null));
  syncFocusTargets();
  if(fly)flyToNode(idx,1.15);
  if(graph.sourceKind==='galaxy'&&!cached){
   const seq=++detailSeq;
   try{
    const res=await centerApi('memory/galaxy-data',{command:'detail',args:[node.id]});
    if(res&&!res.error){
     detailCache.set(node.id,res);
     if(detailCache.size>64){const first=detailCache.keys().next().value;detailCache.delete(first);}
     if(seq===detailSeq&&selectedIdx===idx)renderDetailContent(node,res);
    }else if(seq===detailSeq&&selectedIdx===idx){renderDetailContent(node,null);}
   }catch(_e){if(seq===detailSeq&&selectedIdx===idx)renderDetailContent(node,null);}
  }
 }

 function applyGraph(nextGraph){
  graph=nextGraph;
  spatial=nebulaSpatialIndex(graph.nodes,56);
  const n=graph.nodes.length;
  focusCurr=new Float32Array(n);focusTarget=new Float32Array(n);
  screenX=new Float32Array(n);screenY=new Float32Array(n);screenR=new Float32Array(n);
  nodesByWeight=new Int32Array(n);
  for(let i=0;i<n;i++)nodesByWeight[i]=i;
  nodesByWeight.sort((a,b)=>graph.nodes[b].weight-graph.nodes[a].weight);
  cachedFocusIdx=-2;cachedAdjSet=null;cachedIncidentSet=null;
  focusCurr.fill(0.56);focusTarget.fill(0.56);
  hoverIdx=-1;selectedIdx=-1;clusterFilter='';detailEl.classList.remove('open');detailEl.hidden=true;
  const empty=$('nebula-empty');
  if(empty)empty.hidden=n>0;
  renderClusterBar();
  updateStatus();
  syncFocusTargets();
  fitView(true);
 }

 async function load(force=false){
  if(loaded&&!force&&graph.nodes.length){updateStatus();wake();return true;}
  const seq=++loadSeq;
  updateStatus(T('正在构建记忆星云…'));
  let raw=null;
  try{
   const res=await centerApi('memory/galaxy-data',{command:'snapshot',args:[]});
   if(res&&!res.error&&Array.isArray(res.nodes)&&res.nodes.length)raw=res;
  }catch(_e){}
  if(seq!==loadSeq)return false;
  if(!memoryData&&(!raw||!raw.nodes?.length)){
   try{
    const cat=await centerApi('memory');
    if(cat?.catalog){memoryData=cat.catalog;memoryStamp=cat.generated_at||memoryStamp;}
   }catch(_e){}
  }
  if(seq!==loadSeq)return false;
  loaded=true;
  applyGraph(nebulaNormalizeGraph(raw,memoryData));
  return graph.nodes.length>0;
 }

 function drawBackdrop(w,h){
  const spec=themeSpec;
  const cx=w*0.48+cam.x*0.04,cy=h*0.46+cam.y*0.04;
  const grad=ctx.createRadialGradient(cx,cy,Math.min(w,h)*0.04,w*0.5,h*0.5,Math.max(w,h)*0.78);
  grad.addColorStop(0,spec.bgInner);
  grad.addColorStop(1,spec.bgOuter);
  ctx.fillStyle=grad;
  ctx.fillRect(0,0,w,h);
  if(spec.gridStyle==='stars'){
   ctx.fillStyle=spec.gridColor;
   for(let i=0;i<bgStars.length;i++){
    const st=bgStars[i];
    const sx=((st.rx*w+cam.x*0.035)%w+w)%w;
    const sy=((st.ry*h+cam.y*0.035)%h+h)%h;
    ctx.globalAlpha=st.a;
    ctx.beginPath();ctx.arc(sx,sy,st.r,0,6.2831853);ctx.fill();
   }
   ctx.globalAlpha=1;
  }else if(spec.gridStyle==='rings'){
   ctx.strokeStyle=spec.gridColor;ctx.lineWidth=1;
   const ox=w*0.5+cam.x*0.08,oy=h*0.5+cam.y*0.08;
   for(let r=120;r<=Math.max(w,h)*0.75;r+=140){
    ctx.beginPath();ctx.arc(ox,oy,r,0,6.2831853);ctx.stroke();
   }
  }else if(spec.gridStyle==='swiss'){
   const step=Math.max(28,Math.min(56,38*Math.sqrt(cam.scale)));
   const ox=((w*0.5+cam.x*0.25)%step+step)%step;
   const oy=((h*0.5+cam.y*0.25)%step+step)%step;
   ctx.fillStyle=spec.gridColor;
   for(let x=ox;x<w;x+=step){
    for(let y=oy;y<h;y+=step)ctx.fillRect(x-0.6,y-0.6,1.2,1.2);
   }
  }
 }

 function drawScene(dt){
  const w=viewW,h=viewH,spec=themeSpec,nodes=graph.nodes,edges=graph.edges,clusters=graph.clusters;
  ctx.setTransform(dpr,0,0,dpr,0,0);
  drawBackdrop(w,h);
  if(!nodes.length)return;

  const focusIdx=hoverIdx>=0?hoverIdx:selectedIdx;
  const hasFocus=focusIdx>=0;
  const hasHighlight=hasFocus||!!clusterFilter||!!queryText;
  const k=isReduced()?1:(1-Math.exp(-dt*14));
  let focusMoving=false;
  for(let i=0;i<nodes.length;i++){
   const diff=focusTarget[i]-focusCurr[i];
   if(Math.abs(diff)>0.004){focusCurr[i]+=diff*k;focusMoving=true;}else{focusCurr[i]=focusTarget[i];}
   screenX[i]=w*0.5+cam.x+nodes[i].x*cam.scale;
   screenY[i]=h*0.5+cam.y+nodes[i].y*cam.scale;
   const boost=1+Math.max(0,focusCurr[i]-0.56)*0.54;
   screenR[i]=Math.max(2.1,Math.min(26,nodes[i].r*Math.pow(cam.scale,0.58)*boost));
  }
  const targetBlend=hasHighlight?1:0;
  if(Math.abs(targetBlend-focusBlend)>0.004){focusBlend+=(targetBlend-focusBlend)*k;focusMoving=true;}else{focusBlend=targetBlend;}

  // Pass 1: Subtle clean cluster nebula atmospheric halos (no muddy smog)
  const haloDim=1-focusBlend*0.65;
  for(let ci=0;ci<clusters.length;ci++){
   const c=clusters[ci];
   if(c.count<2)continue;
   const sx=w*0.5+cam.x+c.cx*cam.scale,sy=h*0.5+cam.y+c.cy*cam.scale;
   const sr=Math.max(46,Math.min(280,c.radius*cam.scale*0.92));
   if(sx+sr<0||sx-sr>w||sy+sr<0||sy-sr>h)continue;
   const ci=c.colorIndex%spec.palette.length;
   const activeBoost=clusterFilter===c.id?1.45:haloDim;
   const sprite=glowSprites[ci];
   if(sprite){
    ctx.globalAlpha=Math.min(0.42,spec.haloAlpha*activeBoost*(spec.isDark?1.95:2.4));
    ctx.drawImage(sprite,sx-sr,sy-sr,sr*2,sr*2);
    ctx.globalAlpha=1;
   }else{
    const col=spec.palette[ci];
    const grad=ctx.createRadialGradient(sx,sy,0,sx,sy,sr);
    grad.addColorStop(0,nebulaHexRgba(col,spec.haloAlpha*activeBoost));
    grad.addColorStop(0.55,nebulaHexRgba(col,spec.haloAlpha*0.32*activeBoost));
    grad.addColorStop(1,nebulaHexRgba(col,0));
    ctx.fillStyle=grad;
    ctx.beginPath();ctx.arc(sx,sy,sr,0,6.2831853);ctx.fill();
   }
  }

  // Pass 2: Background / non-focal edges batched into <= 3 strokes for 60fps at thousands of edges
  const margin=48;
  if(focusIdx!==cachedFocusIdx){
   cachedFocusIdx=focusIdx;
   cachedIncidentSet=hasFocus?new Set(graph.incidentEdges[focusIdx]):null;
   cachedAdjSet=hasFocus?new Set(graph.adjacency[focusIdx]):null;
  }
  const incidentSet=cachedIncidentSet;
  if(focusBlend>0.35&&hasFocus){
   ctx.beginPath();
   for(let ei=0;ei<edges.length;ei++){
    if(incidentSet&&incidentSet.has(ei))continue;
    const e=edges[ei],x1=screenX[e.a],y1=screenY[e.a],x2=screenX[e.b],y2=screenY[e.b];
    if((x1<-margin&&x2<-margin)||(x1>w+margin&&x2>w+margin)||(y1<-margin&&y2<-margin)||(y1>h+margin&&y2>h+margin))continue;
    const mx=(x1+x2)*0.5-(y2-y1)*0.07,my=(y1+y2)*0.5+(x2-x1)*0.07;
    ctx.moveTo(x1,y1);ctx.quadraticCurveTo(mx,my,x2,y2);
   }
   ctx.strokeStyle=spec.edgeDim;
   ctx.lineWidth=0.75;
   ctx.stroke();
  }else{
   const tiers=[{w:0.7,a:spec.isDark?0.13:0.12},{w:1.1,a:spec.isDark?0.23:0.20},{w:1.55,a:spec.isDark?0.34:0.29}];
   for(let ti=0;ti<3;ti++){
    ctx.beginPath();
    for(let ei=0;ei<edges.length;ei++){
     if(incidentSet&&incidentSet.has(ei))continue;
     const e=edges[ei];
     const bucket=e.weight<0.4?0:(e.weight<0.7?1:2);
     if(bucket!==ti)continue;
     const x1=screenX[e.a],y1=screenY[e.a],x2=screenX[e.b],y2=screenY[e.b];
     if((x1<-margin&&x2<-margin)||(x1>w+margin&&x2>w+margin)||(y1<-margin&&y2<-margin)||(y1>h+margin&&y2>h+margin))continue;
     const bend=e.cross?0.10:0.065;
     const mx=(x1+x2)*0.5-(y2-y1)*bend,my=(y1+y2)*0.5+(x2-x1)*bend;
     ctx.moveTo(x1,y1);ctx.quadraticCurveTo(mx,my,x2,y2);
    }
    const dimMul=1-focusBlend*0.62;
    ctx.strokeStyle=spec.edgeIdle+(tiers[ti].a*dimMul).toFixed(3)+')';
    ctx.lineWidth=tiers[ti].w;
    ctx.stroke();
   }
  }

  // Pass 3: Unfocused & idle nodes using pre-baked offscreen glow sprites (O(1) stamp per node!)
  const adjSet=cachedAdjSet;
  const drawNode=(i,isHero)=>{
   const sx=screenX[i],sy=screenY[i],sr=screenR[i];
   if(sx<-40||sx>w+40||sy<-40||sy>h+40)return;
   const n=nodes[i],fc=focusCurr[i];
   const alpha=spec.dimNodeAlpha+(1-spec.dimNodeAlpha)*Math.min(1,fc*1.12);
   const ci=n.clusterColorIdx%spec.palette.length;
   const col=spec.palette[ci];
   const sprite=glowSprites[ci];
   if(sprite&&(sr>=2.6||isHero)&&alpha>0.24){
    const gs=sr*spec.glowScale*(isHero?1.35:1.0);
    ctx.globalAlpha=Math.min(1,alpha*(isHero?0.95:0.78));
    ctx.drawImage(sprite,sx-gs,sy-gs,gs*2,gs*2);
   }
   ctx.globalAlpha=alpha;
   ctx.fillStyle=col;
   ctx.beginPath();ctx.arc(sx,sy,sr,0,6.2831853);ctx.fill();
   // Specular inner highlight & crisp rim
   if(sr>=4.2||isHero){
    ctx.fillStyle=spec.isDark?'rgba(255,255,255,.34)':'rgba(255,255,255,.55)';
    ctx.beginPath();ctx.arc(sx-sr*0.28,sy-sr*0.28,sr*0.32,0,6.2831853);ctx.fill();
   }
   if(isHero||i===selectedIdx||fc>0.78){
    ctx.strokeStyle=i===focusIdx?spec.rim:nebulaHexRgba(col,spec.isDark?0.85:0.75);
    ctx.lineWidth=i===focusIdx?1.8:1.2;
    ctx.beginPath();ctx.arc(sx,sy,sr+2.2,0,6.2831853);ctx.stroke();
   }
   // Subtle animated breathing corona on active focal node (off in reduced motion)
   if(i===focusIdx&&!isReduced()){
    const wave=(Math.sin(pulsePhase*2.6)+1)*0.5;
    ctx.globalAlpha=0.18+(1-wave)*0.28;
    ctx.strokeStyle=col;
    ctx.lineWidth=1.3;
    ctx.beginPath();ctx.arc(sx,sy,sr+4+wave*6.5,0,6.2831853);ctx.stroke();
   }
   ctx.globalAlpha=1;
  };

  for(let i=0;i<nodes.length;i++){
   if(i===focusIdx||(adjSet&&adjSet.has(i)))continue;
   drawNode(i,false);
  }

  // Pass 4: Hero incident edges (focal node <-> direct neighbors) with chromatic gradients + flow dot
  if(hasFocus&&incidentSet){
   const fNode=nodes[focusIdx];
   const fCol=spec.palette[fNode.clusterColorIdx%spec.palette.length];
   for(const ei of incidentSet){
    const e=edges[ei];
    const other=e.a===focusIdx?e.b:e.a;
    const x1=screenX[focusIdx],y1=screenY[focusIdx],x2=screenX[other],y2=screenY[other];
    const oCol=spec.palette[nodes[other].clusterColorIdx%spec.palette.length];
    const bend=e.cross?0.11:0.07;
    const mx=(x1+x2)*0.5-(y2-y1)*bend,my=(y1+y2)*0.5+(x2-x1)*bend;
    const grad=ctx.createLinearGradient(x1,y1,x2,y2);
    const ea=(0.68+e.weight*0.26)*Math.max(0.45,focusBlend);
    grad.addColorStop(0,nebulaHexRgba(fCol,ea));
    grad.addColorStop(1,nebulaHexRgba(oCol,ea*0.86));
    const lw=1.7+e.weight*1.35;
    ctx.lineCap='round';
    if(spec.isDark){
     ctx.strokeStyle=nebulaHexRgba(fCol,0.16*Math.max(0.4,focusBlend));
     ctx.lineWidth=lw+3.0;
     ctx.beginPath();ctx.moveTo(x1,y1);ctx.quadraticCurveTo(mx,my,x2,y2);ctx.stroke();
    }
    ctx.strokeStyle=grad;
    ctx.lineWidth=lw;
    ctx.beginPath();ctx.moveTo(x1,y1);ctx.quadraticCurveTo(mx,my,x2,y2);ctx.stroke();
    if(!isReduced()){
     const t=((pulsePhase*0.42+ei*0.17)%1);
     const inv=1-t;
     const px=inv*inv*x1+2*inv*t*mx+t*t*x2;
     const py=inv*inv*y1+2*inv*t*my+t*t*y2;
     ctx.fillStyle=spec.isDark?'rgba(255,255,255,.82)':fCol;
     ctx.globalAlpha=0.72*focusBlend;
     ctx.beginPath();ctx.arc(px,py,1.9,0,6.2831853);ctx.fill();
     ctx.globalAlpha=1;
    }
   }
   // Pass 5: Direct neighbors then focal node on top
   for(const ni of adjSet)drawNode(ni,true);
   drawNode(focusIdx,true);
  }

  // Pass 6: Collision-free editorial labels
  const placed=[];
  const fits=(x,y,bw,bh)=>{
   for(let i=0;i<placed.length;i++){
    const p=placed[i];
    if(x<p.x+p.w+6&&x+bw+6>p.x&&y<p.y+p.h+4&&y+bh+4>p.y)return false;
   }
   placed.push({x,y,w:bw,h:bh});
   return true;
  };
  const drawPill=(text,x,y,isPrimary)=>{
   const short=text.length>22?text.slice(0,21)+'…':text;
   ctx.font=(isPrimary?'600 12px ':'500 11px ')+'"SF Pro Text",-apple-system,BlinkMacSystemFont,"PingFang SC",sans-serif';
   const tw=ctx.measureText(short).width;
   const bw=tw+14,bh=isPrimary?22:20;
   const bx=Math.max(8,Math.min(w-bw-8,x-bw*0.5));
   const by=Math.max(8,Math.min(h-bh-8,y));
   if(!isPrimary&&!fits(bx,by,bw,bh))return;
   if(isPrimary)placed.push({x:bx,y:by,w:bw,h:bh});
   ctx.fillStyle=spec.labelBg;
   ctx.strokeStyle=spec.labelBorder;
   ctx.lineWidth=1;
   ctx.beginPath();
   if(typeof ctx.roundRect==='function')ctx.roundRect(bx,by,bw,bh,7);else ctx.rect(bx,by,bw,bh);
   ctx.fill();ctx.stroke();
   ctx.fillStyle=spec.label;
   ctx.textAlign='center';ctx.textBaseline='middle';
   ctx.fillText(short,bx+bw*0.5,by+bh*0.5+0.5);
  };

  if(hasFocus){
   drawPill(nodes[focusIdx].title,screenX[focusIdx],screenY[focusIdx]-screenR[focusIdx]-28,true);
   let nCount=0;
   for(const ni of adjSet){
    if(nCount>=12)break;
    const sx=screenX[ni],sy=screenY[ni];
    if(sx<20||sx>w-20||sy<20||sy>h-20)continue;
    drawPill(nodes[ni].title,sx,sy+screenR[ni]+6,false);
    nCount++;
   }
  }else{
   // Cluster titles when zoomed out
   if(cam.scale<1.18){
    ctx.font='600 11.5px "SF Pro Text",-apple-system,BlinkMacSystemFont,"PingFang SC",sans-serif';
    ctx.fillStyle=spec.clusterLabel;
    ctx.textAlign='center';ctx.textBaseline='middle';
    for(let ci=0;ci<clusters.length&&ci<14;ci++){
     const c=clusters[ci];
     const sx=w*0.5+cam.x+c.cx*cam.scale,sy=h*0.5+cam.y+(c.cy-c.radius*0.46)*cam.scale;
     if(sx<40||sx>w-40||sy<44||sy>h-44)continue;
     const tw=ctx.measureText(c.title).width+12;
     if(fits(sx-tw*0.5,sy-9,tw,18))ctx.fillText(c.title,sx,sy);
    }
   }
   // Top-importance or matched node labels (pre-sorted by weight, zero per-frame sort/alloc)
   const budget=cam.scale>1.25?26:(cam.scale>0.75?16:8);
   const maxPills=budget+14;
   for(let k=0;k<nodesByWeight.length&&placed.length<maxPills;k++){
    const idx=nodesByWeight[k];
    if(focusCurr[idx]<0.45)continue;
    const sx=screenX[idx],sy=screenY[idx];
    if(sx<30||sx>w-30||sy<46||sy>h-46)continue;
    drawPill(nodes[idx].title,sx,sy+screenR[idx]+6,false);
   }
  }
  return focusMoving;
 }

 function frame(ts){
  rafId=0;
  if(!active)return;
  const dt=lastTs?Math.min((ts-lastTs)/1000,0.05):0.016;
  lastTs=ts;
  if(!isReduced())pulsePhase+=dt;
  const camSettled=nebulaStepCamera(cam,dt,isReduced());
  const focusMoving=drawScene(dt);
  let tipMoving=false;
  if(tipState.visible&&tooltip){
   const tk=isReduced()?1:(1-Math.exp(-dt*22));
   const dx=tipState.tx-tipState.x,dy=tipState.ty-tipState.y;
   if(Math.abs(dx)>0.2||Math.abs(dy)>0.2){
    tipState.x+=dx*tk;tipState.y+=dy*tk;tipMoving=true;
   }else{tipState.x=tipState.tx;tipState.y=tipState.ty;}
   tooltip.style.transform=`translate3d(${tipState.x.toFixed(1)}px,${tipState.y.toFixed(1)}px,0)`;
  }
  const hasAnimatedFocus=(hoverIdx>=0||selectedIdx>=0)&&!isReduced();
  if(!camSettled||focusMoving||tipMoving||hasAnimatedFocus){
   rafId=requestAnimationFrame(frame);
  }
 }

 function pointerToWorld(e){
  const rect=canvas.getBoundingClientRect();
  const px=e.clientX-rect.left,py=e.clientY-rect.top;
  return {px,py,wx:(px-viewW*0.5-cam.x)/cam.scale,wy:(py-viewH*0.5-cam.y)/cam.scale};
 }

 canvas.addEventListener('pointerdown',e=>{
  if(e.button!==0)return;
  try{canvas.setPointerCapture(e.pointerId);}catch(_e){}
  const now=performance.now();
  cam.dragging=true;cam.vx=0;cam.vy=0;
  dragStart={x:e.clientX,y:e.clientY,camTx:cam.tx,camTy:cam.ty,moved:false,lastX:e.clientX,lastY:e.clientY,lastT:now};
  canvas.classList.add('is-dragging');
  updateTooltip(-1,0,0);
  wake();
 });

 canvas.addEventListener('pointermove',e=>{
  const {px,py,wx,wy}=pointerToWorld(e);
  if(cam.dragging){
   const dx=e.clientX-dragStart.x,dy=e.clientY-dragStart.y;
   if(Math.hypot(dx,dy)>4)dragStart.moved=true;
   cam.tx=dragStart.camTx+dx;cam.ty=dragStart.camTy+dy;
   const now=performance.now(),dt=Math.max(4,now-dragStart.lastT)/1000;
   const ivx=(e.clientX-dragStart.lastX)/dt,ivy=(e.clientY-dragStart.lastY)/dt;
   cam.vx=cam.vx*0.45+ivx*0.55;cam.vy=cam.vy*0.45+ivy*0.55;
   dragStart.lastX=e.clientX;dragStart.lastY=e.clientY;dragStart.lastT=now;
   wake();
   return;
  }
  const hit=spatial.hitTest(wx,wy,cam.scale,clusterFilter);
  if(hit!==hoverIdx){
   hoverIdx=hit;
   canvas.classList.toggle('is-pointer',hit>=0);
   syncFocusTargets();
  }
  updateTooltip(hit,px,py);
 });

 function endDrag(e,allowClick){
  if(!cam.dragging)return;
  cam.dragging=false;
  canvas.classList.remove('is-dragging');
  if(e&&e.pointerId!=null){try{canvas.releasePointerCapture(e.pointerId);}catch(_e){}}
  if(performance.now()-dragStart.lastT>90){cam.vx=0;cam.vy=0;}
  const clampedSpeed=Math.hypot(cam.vx,cam.vy);
  if(clampedSpeed>2200){const s=2200/clampedSpeed;cam.vx*=s;cam.vy*=s;}
  if(allowClick&&!dragStart.moved&&e){
   const {wx,wy}=pointerToWorld(e);
   const hit=spatial.hitTest(wx,wy,cam.scale,clusterFilter);
   selectNode(hit,hit>=0);
  }
  wake();
 }
 canvas.addEventListener('pointerup',e=>endDrag(e,true));
 canvas.addEventListener('pointercancel',e=>endDrag(e,false));
 window.addEventListener('blur',()=>endDrag(null,false));

 canvas.addEventListener('pointerleave',()=>{
  if(cam.dragging)return;
  if(hoverIdx>=0){hoverIdx=-1;canvas.classList.remove('is-pointer');syncFocusTargets();}
  updateTooltip(-1,0,0);
 });

 canvas.addEventListener('dblclick',e=>{
  const {wx,wy}=pointerToWorld(e);
  const hit=spatial.hitTest(wx,wy,cam.scale,clusterFilter);
  if(hit>=0)selectNode(hit,true);else fitView(false,clusterFilter);
 });

 canvas.addEventListener('wheel',e=>{
  e.preventDefault();
  const rect=canvas.getBoundingClientRect();
  const px=e.clientX-rect.left,py=e.clientY-rect.top;
  const delta=e.deltaMode===1?e.deltaY*24:e.deltaY;
  const sens=e.ctrlKey?0.0095:0.0022;
  const factor=Math.exp(-Math.max(-180,Math.min(180,delta))*sens);
  nebulaZoomAt(cam,px,py,viewW,viewH,factor,isReduced());
  wake();
 },{passive:false});

 canvas.addEventListener('keydown',e=>{
  if(e.key==='Escape'){selectNode(-1,false);return;}
  if(e.key==='0'||e.key==='r'||e.key==='R'){e.preventDefault();fitView(false,clusterFilter);return;}
  if(e.key==='+'||e.key==='='){e.preventDefault();nebulaZoomAt(cam,viewW*0.5,viewH*0.5,viewW,viewH,1.25,isReduced());wake();return;}
  if(e.key==='-'||e.key==='_'){e.preventDefault();nebulaZoomAt(cam,viewW*0.5,viewH*0.5,viewW,viewH,0.8,isReduced());wake();return;}
  const step=70;
  if(e.key==='ArrowLeft'){e.preventDefault();cam.tx+=step;wake();}
  else if(e.key==='ArrowRight'){e.preventDefault();cam.tx-=step;wake();}
  else if(e.key==='ArrowUp'){e.preventDefault();cam.ty+=step;wake();}
  else if(e.key==='ArrowDown'){e.preventDefault();cam.ty-=step;wake();}
 });

 $('nebula-cluster-bar')?.addEventListener('click',e=>{
  const btn=e.target.closest('[data-nc]');if(!btn)return;
  const cid=btn.dataset.nc||'';
  clusterFilter=clusterFilter===cid?'':cid;
  renderClusterBar();syncFocusTargets();fitView(false,clusterFilter);
 });
 $('nebula-zoom-in')?.addEventListener('click',()=>{nebulaZoomAt(cam,viewW*0.5,viewH*0.5,viewW,viewH,1.28,isReduced());wake();});
 $('nebula-zoom-out')?.addEventListener('click',()=>{nebulaZoomAt(cam,viewW*0.5,viewH*0.5,viewW,viewH,0.78,isReduced());wake();});
 $('nebula-fit')?.addEventListener('click',()=>fitView(false,clusterFilter));
 $('nebula-reset')?.addEventListener('click',()=>{clusterFilter='';queryText='';serverSearchIds=null;if($('memory-query'))$('memory-query').value='';selectNode(-1,false);renderClusterBar();updateStatus();fitView(false);});
 $('nebula-reload')?.addEventListener('click',()=>{detailCache.clear();load(true);});
 $('nebula-detail-close')?.addEventListener('click',()=>selectNode(-1,false));
 $('nebula-to-text')?.addEventListener('click',()=>setMemoryPresentation('text'));
 $('nebula-focus-cluster')?.addEventListener('click',()=>{
  if(selectedIdx<0)return;
  const cid=graph.nodes[selectedIdx].clusterId;
  clusterFilter=clusterFilter===cid?'':cid;
  renderClusterBar();syncFocusTargets();
  const focusBtn=$('nebula-focus-cluster');
  if(focusBtn)focusBtn.textContent=clusterFilter===cid?T('显示全部主题'):T('仅看该主题');
 });
 $('nebula-open-text')?.addEventListener('click',()=>{
  if(selectedIdx<0)return;
  const cid=graph.nodes[selectedIdx].catalogId;
  if(!cid)return;
  setMemoryPresentation('text').then(()=>{setMemoryMode('detail',cid);});
 });
 detailScroll?.addEventListener('click',e=>{
  const chip=e.target.closest('[data-nd-node]');if(!chip)return;
  const ni=Number(chip.dataset.ndNode);
  if(Number.isInteger(ni))selectNode(ni,true);
 });

 stage.addEventListener('keydown',e=>{if(e.key==='Escape'&&selectedIdx>=0){e.preventDefault();selectNode(-1,false);}});
 if(typeof ResizeObserver==='function'){new ResizeObserver(()=>resize()).observe(stage);}
 if(typeof MutationObserver==='function'&&document.documentElement){
  new MutationObserver(()=>{rebuildSprites();renderClusterBar();if(selectedIdx>=0)renderDetailContent(graph.nodes[selectedIdx],detailCache.get(graph.nodes[selectedIdx].id));wake();const f=$('memory-galaxy-frame');if(f&&f.contentWindow&&memoryNebulaLegacy)f.contentWindow.postMessage({type:'cg-galaxy-theme',style:document.documentElement?.dataset?.style||'prism',theme:document.documentElement?.dataset?.theme||'dark',reduced:isReduced()},location.origin);}).observe(document.documentElement,{attributes:true,attributeFilter:['data-theme','data-style']});
 }
 reduceMQ.addEventListener?.('change',()=>{if(isReduced()){cam.vx=0;cam.vy=0;cam.x=cam.tx;cam.y=cam.ty;cam.scale=cam.tScale;focusCurr.set(focusTarget);}wake();});
 document.addEventListener('visibilitychange',()=>{if(document.hidden&&rafId){cancelAnimationFrame(rafId);rafId=0;}else if(!document.hidden&&active)wake();});

 return {
  setActive(on){
   active=!!on;
   if(!active){if(rafId){cancelAnimationFrame(rafId);rafId=0;}updateTooltip(-1,0,0);return;}
   resize();
   if(!loaded)load(false);else wake();
  },
  load,
  setQuery(q){
   queryText=String(q||'').trim().toLocaleLowerCase();
   serverSearchIds=null;
   clearTimeout(searchTimer);
   syncFocusTargets();
   updateStatus();
   if(queryText&&graph.sourceKind==='galaxy'){
    const captured=queryText;
    searchTimer=setTimeout(async()=>{
     try{
      const res=await centerApi('memory/galaxy-data',{command:'search',args:[captured]});
      if(captured!==queryText||!Array.isArray(res))return;
      const ids=new Set();
      for(const item of res){const id=typeof item==='string'?item:String(item?.id??item?.event_id??'');if(id)ids.add(id);}
      serverSearchIds=ids;
      syncFocusTargets();updateStatus();
     }catch(_e){}
    },220);
   }
  },
  focusFirstMatch(){
   const set=activeSearchSet();
   if(!set||!set.size)return;
   for(let i=0;i<graph.nodes.length;i++){
    if(set.has(graph.nodes[i].id)){selectNode(i,true);return;}
   }
  },
  onCatalogUpdated(){
   if(graph.sourceKind==='catalog'||!graph.nodes.length){
    if(memoryData&&loaded)applyGraph(nebulaNormalizeGraph(null,memoryData));
   }
  }
 };
}

let memoryPresentation='text',memoryNebulaLegacy=false;
try{if(localStorage.getItem('cg-memory-presentation')==='nebula')memoryPresentation='nebula'}catch(e){}
const memoryNebula=createMemoryNebula();

function syncMemoryNebulaVisibility(){
 const page=$('memory-page'),stage=$('memory-nebula-stage'),frame=$('memory-galaxy-frame'),legacyBar=$('nebula-legacy-bar');
 const pageVisible=page.getClientRects().length>0&&page.style.display!=='none';
 const active=memoryPresentation==='nebula'&&pageVisible;
 if(stage)stage.hidden=!(memoryPresentation==='nebula'&&!memoryNebulaLegacy);
 if(frame)frame.hidden=!(memoryPresentation==='nebula'&&memoryNebulaLegacy);
 if(legacyBar)legacyBar.hidden=!(memoryPresentation==='nebula'&&memoryNebulaLegacy);
 if(memoryNebula)memoryNebula.setActive(active&&!memoryNebulaLegacy);
 if(active&&memoryNebulaLegacy&&frame){
  if(!frame.hasAttribute('src'))frame.src='v1/memory/galaxy-view';
  if(frame.contentWindow){
   frame.contentWindow.postMessage({type:'cg-galaxy-active',active:true},location.origin);
   frame.contentWindow.postMessage({type:'cg-galaxy-theme',style:document.documentElement?.dataset?.style||'prism',theme:document.documentElement?.dataset?.theme||'dark',reduced:typeof matchMedia==='function'&&matchMedia('(prefers-reduced-motion: reduce)').matches},location.origin);
  }
 }else if(frame&&frame.contentWindow){
  frame.contentWindow.postMessage({type:'cg-galaxy-active',active:false},location.origin);
 }
}
function applyMemoryPresentation(){
 const nebula=memoryPresentation==='nebula';
 $('memory-page').classList.toggle('memory-nebula',nebula);
 if($('memory-nebula-stage'))$('memory-nebula-stage').hidden=!(nebula&&!memoryNebulaLegacy);
 $('memory-galaxy-frame').hidden=!(nebula&&memoryNebulaLegacy);
 if($('nebula-legacy-bar'))$('nebula-legacy-bar').hidden=!(nebula&&memoryNebulaLegacy);
 if($('nebula-legacy-toggle'))$('nebula-legacy-toggle').setAttribute('aria-pressed',String(memoryNebulaLegacy));
 document.querySelectorAll('[data-memory-presentation]').forEach(b=>{b.setAttribute('aria-pressed',String(b.dataset.memoryPresentation===memoryPresentation));const label=b.dataset.memoryPresentation==='nebula'?(LANG==='en'?'Nebula view':'星云模式'):(LANG==='en'?'Text view':'文字模式');b.title=label;b.setAttribute('aria-label',label)});
}
let memorySwitchSerial=0,memorySwitchAnimations=[];
function waitMemorySwitchAnimations(animations,timeout){return new Promise(resolve=>{const timer=setTimeout(resolve,timeout);Promise.all(animations.map(a=>a.finished.catch(()=>{}))).then(()=>{clearTimeout(timer);resolve()})})}

function memoryPresentationElements(){return memoryPresentation==='nebula'?(memoryNebulaLegacy?[$('memory-galaxy-frame')]:[$('memory-nebula-stage')]).filter(Boolean):[$('memory-layout'),document.querySelector('.memory-export'),$('memory-note')].filter(Boolean)}
async function setMemoryPresentation(mode){
 if(!['text','nebula'].includes(mode))return;
 const serial=++memorySwitchSerial;memorySwitchAnimations.forEach(a=>a.cancel());memorySwitchAnimations=[];
 if(mode===memoryPresentation)return;
 const reduce=matchMedia('(prefers-reduced-motion: reduce)').matches,visible=$('memory-page').getClientRects().length>0;
 if(!reduce&&visible){
  memorySwitchAnimations=memoryPresentationElements().map(el=>el.animate([{opacity:1,transform:'translateY(0)'},{opacity:0,transform:'translateY(-4px)'}],{duration:100,easing:'ease-in',fill:'both'}));
  await waitMemorySwitchAnimations(memorySwitchAnimations,220);
  if(serial!==memorySwitchSerial)return;
  memorySwitchAnimations.forEach(a=>a.cancel());memorySwitchAnimations=[];
 }
 memoryPresentation=mode;try{localStorage.setItem('cg-memory-presentation',mode)}catch(e){}
 applyMemoryPresentation();syncMemoryNebulaVisibility();if(mode==='text'){if(memoryData)renderMemory();loadMemory();}
 if(!reduce&&visible){
  memorySwitchAnimations=memoryPresentationElements().map(el=>el.animate([{opacity:0,transform:'translateY(6px) scale(.995)'},{opacity:1,transform:'translateY(0) scale(1)'}],{duration:220,easing:'cubic-bezier(.2,.7,.2,1)',fill:'both'}));
  await waitMemorySwitchAnimations(memorySwitchAnimations,340);
  if(serial===memorySwitchSerial){memorySwitchAnimations.forEach(a=>a.cancel());memorySwitchAnimations=[];}
 }
}

$('nebula-legacy-toggle')?.addEventListener('click',()=>{memoryNebulaLegacy=!memoryNebulaLegacy;applyMemoryPresentation();syncMemoryNebulaVisibility();});
$('nebula-back-native')?.addEventListener('click',()=>{memoryNebulaLegacy=false;applyMemoryPresentation();syncMemoryNebulaVisibility();});
document.querySelectorAll('[data-memory-presentation]').forEach(b=>b.onclick=()=>setMemoryPresentation(b.dataset.memoryPresentation));$('memory-galaxy-frame').onload=syncMemoryNebulaVisibility;new MutationObserver(syncMemoryNebulaVisibility).observe($('memory-page'),{attributes:true,attributeFilter:['style','hidden']});applyMemoryPresentation();

async function loadMemory(force=false){
  applyMemoryPresentation();
  if(memoryPresentation==='nebula'){
    syncMemoryNebulaVisibility();
    if(memoryNebulaLegacy){
      if(!force)return true;
      const galaxy=$('memory-galaxy-frame').contentWindow;
      if(typeof galaxy?.load!=='function')return null;
      galaxy.load();
      return null;
    }
    if(memoryNebula)return await memoryNebula.load(force);
    return true;
  }
  if(memoryLoading){
    if(!force)return memoryLoading;
    await memoryLoading;
  }
  const request=readMemoryCatalog(force);
  memoryLoading=request;
  try{return await request;}
  finally{if(memoryLoading===request)memoryLoading=null;}
}
async function readMemoryCatalog(force){try{const d=await centerApi('memory'+(memoryStamp&&!force?'?since='+encodeURIComponent(memoryStamp):''));if(d.catalog){memoryData=d.catalog;memoryStamp=d.generated_at;renderMemory();if(memoryNebula)memoryNebula.onCatalogUpdated();}else if(!memoryData){renderMemory();if(d.error){$('memory-reader').replaceChildren();}}memoryStatus(d);return !d.error && d.sync?.status!=='error';}catch(e){$('memory-note').textContent=T('读取记忆失败：')+e.message+T('。请重试刷新。');$('memory-note').classList.add('memory-error');return false;}}

function memoryEntry(e,g,full){let h='<article class="card memory-entry"><div class="muted" style="font-size:12px;margin-bottom:8px">'+esc(memoryGroupTitle(g))+'</div><h4>'+esc(e.title)+'</h4>';if(full){let chips='<span class="mstat">'+T('权重 ')+'<b>'+Number(e.weight??0.5).toFixed(2)+'</b>'+(e.weight_pinned?T(' · 已固定'):'')+'</span>';if(e.confidence!=null){chips+='<span class="mstat">'+T('置信度 ')+'<b>'+Number(e.confidence).toFixed(2)+'</b></span>';if(e.confidence_set_at)chips+='<span class="mstat">'+T('可信程度评估于 ')+'<b>'+esc(new Date(e.confidence_set_at).toLocaleDateString(LOCALE()))+'</b></span>';if(e.confidence_valid_until)chips+='<span class="mstat">'+T('有效期至 ')+'<b>'+esc(new Date(e.confidence_valid_until).toLocaleDateString(LOCALE()))+'</b></span>';}if(e.confidence_lapsed)chips+='<span class="mstat lapsed">'+T('⚠︎ 置信度已过期')+'</span>';h+='<div class="mstatbar">'+chips+'</div>';}h+='<p class="memory-text">'+esc(e.reading_text||e.value||T('这条记录没有正文，可展开查看原始记录。'))+'</p>';if(full){h+='<p class="memory-meta">'+esc(e.kind)+' · '+(LANG==='en'?('v'+num(e.version)+' · '):('第 '+num(e.version)+' 版 · '))+esc(e.recorded_at?new Date(e.recorded_at).toLocaleString(LOCALE(),{hour12:false}):T('时间待核对'))+'</p>';if(e.reading_text!==e.value)h+='<details><summary>'+T('记录中的完整正文')+'</summary><p class="memory-text">'+esc(e.value)+'</p></details>';if(e.quotes?.length)h+='<details><summary>'+T('原文依据（')+e.quotes.length+T(' 段）')+'</summary>'+e.quotes.map(q=>'<blockquote class="memory-text">'+esc(q)+'</blockquote>').join('')+'</details>';h+='<details><summary>'+T('原始记录（凭据已隐藏）')+'</summary><pre>'+esc(e.raw)+'</pre></details>';}else{h+='<button type="button" data-memory-entry="'+esc(e.id)+'" style="margin-top:16px">'+T('查看原文与依据 →')+'</button>';}return h+'</article>';}
function setMemoryMode(mode,id=''){memoryMode=mode;memorySelected=id;document.querySelectorAll('[data-memory-mode]').forEach(b=>{const on=b.dataset.memoryMode===mode;b.classList.toggle('on',on);b.setAttribute('aria-selected',String(on));});if(typeof syncSegThumb==='function')document.querySelectorAll('.memory-tabs').forEach(el=>syncSegThumb(el,':scope>button.on',false));renderMemory();window.scrollTo({top:0});}
function renderMemory(){const reader=$('memory-reader');reader.style.setProperty('--memory-font',memoryFont+'px');const groups=memoryData?.groups||[];if(!memoryData){reader.innerHTML='<div class="memory-empty">'+T('还没有可读取的记忆文档。点击“更新记忆文档”生成。')+'</div>';$('memory-list').hidden=true;return;}
 const matched=groups.map(g=>({g,entries:g.entries.filter(e=>memoryMatches(e,g))})).filter(x=>x.entries.length);
 $('memory-sums').innerHTML='<span class="sum"><b>'+num(memoryData.total)+'</b>'+T('当前记忆')+'</span><span class="sum"><b>'+num(groups.length)+'</b>'+T('主题')+'</span><span class="sum"><b>'+num(memoryData.hidden)+'</b>'+T('归档或到期（原始快照保留）')+'</span>';
 const overview=memoryMode==='overview'&&!memoryQuery();$('memory-layout').classList.toggle('overview',overview);$('memory-list').hidden=overview;
 if(overview){reader.innerHTML='<h3>'+T('从一个主题开始')+'</h3><div class="memory-topic-grid">'+groups.map(g=>'<button type="button" class="card memory-topic" data-memory-group="'+esc(g.id)+'"><strong>'+esc(memoryGroupTitle(g))+'<small>'+g.entries.length+T(' 条')+'</small></strong><span class="memory-preview">'+g.entries.slice(0,3).map(e=>esc(e.title)).join(' · ')+'</span><span class="memory-arrow">'+T('阅读主题 →')+'</span></button>').join('')+'</div><p class="muted" style="font-size:12px;margin:16px 0 0">'+T('中文要点逐条整理，完整原文始终保留。主题和条目随文档同步更新。')+'</p>';return;}
 memoryRows=[];matched.forEach(({g,entries})=>{if(memoryMode==='detail')entries.slice().sort((a,b)=>((b.weight??0.5)-(a.weight??0.5))||a.title.localeCompare(b.title,LOCALE())).forEach(e=>memoryRows.push({id:e.id,g,e}));else memoryRows.push({id:g.id,g,entries});});
 if(!memoryRows.some(r=>r.id===memorySelected))memorySelected=memoryRows[0]?.id||'';
 reconcile($('memory-list'),memoryRows.map(r=>'<button type="button" data-memory-row="'+esc(r.id)+'" class="'+(r.id===memorySelected?'on':'')+'" aria-pressed="'+(r.id===memorySelected)+'" title="'+esc((r.e?r.e.title:memoryGroupTitle(r.g))+'\n'+r.g.path)+'"><span>'+esc(r.e?r.e.title:memoryGroupTitle(r.g))+'</span><small>'+esc(r.e?memoryGroupTitle(r.g):r.entries.length+Tc(r.entries.length,' 条记忆',' memory',' memories'))+'</small></button>').join(''));
 const row=memoryRows.find(r=>r.id===memorySelected);if(!row){reader.innerHTML='<div class="memory-empty"><h3>'+T('没有找到相关记忆')+'</h3><p>'+T('试试更短的关键词，或清空搜索查看全部。')+'</p></div>';return;}
 if(row.e){reader.innerHTML=memoryEntry(row.e,row.g,true);return;}
 let h='<h3>'+esc(memoryGroupTitle(row.g))+'</h3>'+(row.g.path?'<p class="memory-path">'+esc(row.g.path)+'</p>':'');
 if(memoryMode==='directory'){h+='<p class="muted" style="font-size:13px">'+T('选择一条记忆，查看完整内容。')+'</p><div class="memory-directory">'+row.entries.map(e=>'<button type="button" data-memory-entry="'+esc(e.id)+'"><span>'+esc(e.title)+'</span><small class="muted">'+esc(e.kind)+' →</small></button>').join('')+'</div>';}else{h+=row.entries.map(e=>memoryEntry(e,row.g,false)).join('');}reader.innerHTML=h;
}
$('memory-page').addEventListener('click',e=>{const mode=e.target.closest('[data-memory-mode]'),row=e.target.closest('[data-memory-row]'),entry=e.target.closest('[data-memory-entry]'),group=e.target.closest('[data-memory-group]');if(mode)setMemoryMode(mode.dataset.memoryMode);else if(row){memorySelected=row.dataset.memoryRow;renderMemory();const again=[...$('memory-list').querySelectorAll('button')].find(x=>x.dataset.memoryRow===row.dataset.memoryRow);if(again)again.focus();}else if(entry){$('memory-query').value='';setMemoryMode('detail',entry.dataset.memoryEntry);}else if(group){$('memory-query').value='';setMemoryMode('outline',group.dataset.memoryGroup);}});
$('memory-query').addEventListener('input',()=>{if(memoryPresentation==='nebula'){if(memoryNebula)memoryNebula.setQuery(memoryQuery());return;}if(memoryMode==='overview'&&memoryQuery())setMemoryMode('detail');else renderMemory();});
$('memory-query').addEventListener('keydown',e=>{if(e.key==='Enter'&&memoryPresentation==='nebula'&&memoryNebula){e.preventDefault();memoryNebula.focusFirstMatch();}});
$('memory-list').addEventListener('keydown',e=>{if(!['ArrowDown','ArrowUp','Home','End'].includes(e.key))return;const buttons=[...$('memory-list').querySelectorAll('button')];if(!buttons.length)return;let i=buttons.indexOf(document.activeElement);i=e.key==='Home'?0:e.key==='End'?buttons.length-1:Math.max(0,Math.min(buttons.length-1,i+(e.key==='ArrowDown'?1:-1)));e.preventDefault();buttons[i].focus();buttons[i].click();const fresh=[...$('memory-list').querySelectorAll('button')];if(fresh[i])fresh[i].focus();});
for(const [id,step] of [['memory-smaller',-1],['memory-larger',1]])$(id).onclick=()=>{memoryFont=Math.max(14,Math.min(22,memoryFont+step));try{localStorage.setItem('cg-memory-font',String(memoryFont));}catch(e){}$('memory-reader').style.setProperty('--memory-font',memoryFont+'px');};
$('memory-open-folder').onclick=async()=>{const b=$('memory-open-folder');b.disabled=true;try{await centerApi('memory/open-folder',{});$('memory-note').classList.remove('memory-error');$('memory-note').textContent=T('已打开文档文件夹，可查看目录、大纲和详细文档。');}catch(e){$('memory-note').classList.add('memory-error');$('memory-note').textContent=e.message;}finally{b.disabled=false;}};
document.querySelectorAll('[data-memory-export]').forEach(b=>{b.onclick=async()=>{const buttons=[...document.querySelectorAll('[data-memory-export]')],note=$('memory-export-note');buttons.forEach(x=>x.disabled=true);note.style.color='var(--muted)';note.textContent=T('正在整理完整文档…');try{const d=await centerApi('memory/export',{kind:b.dataset.memoryExport==='full'?$('memory-export-format').value:b.dataset.memoryExport});note.textContent=T('已生成 ')+d.filename+(d.opened?T('，已在访达显示。'):T('。请用“打开文档文件夹”进入“导出”查看。'));}catch(e){note.style.color='var(--bad)';note.textContent=e.message;}finally{buttons.forEach(x=>x.disabled=false);}};});
$('memory-sync').onclick=async()=>{$('memory-sync').disabled=true;$('memory-note').textContent=T('正在启动同步…');try{const s=await centerApi('memory/sync',{});memoryStatus({sync:s});await loadMemory();}catch(e){memoryStatus({sync:{status:'error',message:T('同步未能启动：')+e.message}});}};

'''

from console.memory_live import CSS as LIVE_CSS, HTML as LIVE_HTML, JS as LIVE_JS
CSS += LIVE_CSS
HTML += LIVE_HTML
JS += LIVE_JS
