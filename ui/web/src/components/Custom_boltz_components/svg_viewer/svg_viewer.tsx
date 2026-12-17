
import React, { useEffect, useRef } from "react";

interface SVG_viewerProps {
 
  blob?: any | null;
  width?: number;
  height?: number;
}

const SVG_viewer: React.FC<SVG_viewerProps> = ({
  blob,
  width = 800,
  height = 600,
}) => {
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    const ctx = canvas?.getContext("2d");

    if (!canvas || !ctx) return;

    let objectUrl: string | null = null;
    let cancelled = false;

    const renderSVG = async () => {
      let source = blob || null;

      if (!source) return;

      objectUrl = URL.createObjectURL(source);

      const img = new Image();

      img.onload = () => {
        if (cancelled) return;

        canvas.width = width;
        canvas.height = height;

        ctx.clearRect(0, 0, width, height);

        ctx.drawImage(img, 0, 0, width, height);

        URL.revokeObjectURL(objectUrl!);
        objectUrl = null;
      };

      img.onerror = () => {
        console.error("Failed to render SVG/image");
      };

      img.src = objectUrl;
    };

    renderSVG();

    return () => {
      cancelled = true;

      if (objectUrl) {
        URL.revokeObjectURL(objectUrl);
      }
    };
  }, [ blob, width, height]);

  return (
    <div className="SVG_viewer-container">
      <canvas
        ref={canvasRef}
        width={width}
        height={height}
        style={{
          border: "1px solid #ccc",
          maxWidth: "100%",
        }}
      />
    </div>
  );
};

export default SVG_viewer;
