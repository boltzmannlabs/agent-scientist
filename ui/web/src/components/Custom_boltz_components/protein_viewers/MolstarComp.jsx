import React, { useEffect, useMemo, useRef } from 'react';
import { Viewer } from 'molstar/lib/apps/viewer/app';
import { Color } from 'molstar/lib/mol-util/color';
import 'molstar/build/viewer/molstar.css';
import '@/components/structure/molstar-theme.css';
import { useTheme } from '@/themes';
import { getViewerThemeTokens, hexToColorInt } from '@/lib/viewer-theme';

const MolstarComp = ({ storagelink, ext }) => {
    const hostRef = useRef(null);
    const viewerRef = useRef(null);
    const { theme, colorMode } = useTheme();
    const tokens = useMemo(() => getViewerThemeTokens(theme, colorMode), [theme, colorMode]);
    const backgroundColorHexRef = useRef(tokens.bg);
    backgroundColorHexRef.current = tokens.bg;

    useEffect(() => {
        const container = hostRef.current;
        if (!container || !storagelink) return;

        let cancelled = false;
        let viewer = null;

        const initViewer = async () => {
            try {
                viewer = await Viewer.create(container, {
                    layoutIsExpanded: false,
                    layoutShowControls: false,
                    layoutShowRemoteState: false,
                    layoutShowSequence: true,
                    layoutShowLog: false,
                    layoutShowLeftPanel: true,
                    viewportShowExpand: true,
                    viewportShowSelectionMode: false,
                    viewportShowAnimation: false,
                    viewportBackgroundColor: backgroundColorHexRef.current,
                    pdbProvider: 'rcsb',
                    emdbProvider: 'rcsb',
                });

                if (cancelled) {
                    viewer.dispose();
                    viewer = null;
                    return;
                }

                viewerRef.current = viewer;

                if (ext === 'sdf') {
                    await viewer.loadStructureFromData(storagelink, 'sdf');
                } else if (ext === 'pdb') {
                    await viewer.loadStructureFromData(storagelink, 'pdb');
                } else if (ext === 'cif') {
                    await viewer.loadStructureFromData(storagelink, 'cif');
                }
            } catch (err) {
                if (!cancelled) {
                    console.error('Error initializing Viewer:', err);
                }
            }
        };

        void initViewer();

        return () => {
            cancelled = true;
            viewerRef.current = null;
            if (viewer) {
                viewer.dispose();
                viewer = null;
            }
        };
    }, [storagelink, ext]);

    useEffect(() => {
        const canvas3d = viewerRef.current?.plugin?.canvas3d;
        if (!canvas3d) return;
        const colorInt = hexToColorInt(tokens.bg, tokens.isDark ? 0x08090c : 0xfafafa);
        canvas3d.setProps({ renderer: { backgroundColor: Color(colorInt) } });
        canvas3d.requestDraw();
    }, [tokens.bg, tokens.isDark]);

    return (
        <div
            ref={hostRef}
            className="mol-star"
            style={{
                position: 'relative',
                height: '60vh',
                minHeight: '50vh',
                overflow: 'hidden',
                borderRadius: '12px',
                border: `1px solid ${tokens.border}`,
                backgroundColor: tokens.bg,
                color: tokens.text,
            }}
        />
    );
};

export default MolstarComp;
