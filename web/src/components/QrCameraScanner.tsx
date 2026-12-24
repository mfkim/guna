import jsQR from "jsqr";
import { Camera, ImageUp, StopCircle } from "lucide-react";
import { type ChangeEvent, useCallback, useEffect, useRef, useState } from "react";

interface BarcodeDetectorLike {
  detect: (source: ImageBitmapSource) => Promise<Array<{ rawValue?: string }>>;
}

type BarcodeDetectorCtor = new (opts?: { formats?: string[] }) => BarcodeDetectorLike;

export function QrCameraScanner({
  onDetected,
}: {
  onDetected: (qrPayload: string) => void;
}) {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const rafRef = useRef<number | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const [scanning, setScanning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const stopCamera = useCallback(() => {
    if (rafRef.current !== null) {
      cancelAnimationFrame(rafRef.current);
      rafRef.current = null;
    }
    if (streamRef.current) {
      for (const track of streamRef.current.getTracks()) {
        track.stop();
      }
      streamRef.current = null;
    }
    if (videoRef.current) {
      videoRef.current.srcObject = null;
    }
    setScanning(false);
  }, []);

  useEffect(() => stopCamera, [stopCamera]);

  const startCamera = useCallback(async () => {
    setError(null);
    if (!navigator.mediaDevices || typeof navigator.mediaDevices.getUserMedia !== "function") {
      setError(
        "이 브라우저에서는 카메라 스캔을 지원하지 않습니다. 사진 선택이나 직접 입력을 이용해 주세요.",
      );
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: {
          facingMode: { ideal: "environment" },
          width: { ideal: 1280 },
          height: { ideal: 720 },
        },
        audio: false,
      });
      streamRef.current = stream;
      setScanning(true);

      const video = videoRef.current;
      if (!video) return;
      video.srcObject = stream;
      await video.play();

      const Detector = (window as unknown as { BarcodeDetector?: BarcodeDetectorCtor })
        .BarcodeDetector;
      const detector = Detector ? new Detector({ formats: ["qr_code"] }) : null;

      const scanFrame = async () => {
        const activeVideo = videoRef.current;
        if (!activeVideo || !streamRef.current) return;

        if (activeVideo.readyState >= HTMLMediaElement.HAVE_ENOUGH_DATA) {
          if (detector) {
            try {
              const found = await detector.detect(activeVideo);
              const val = found[0]?.rawValue?.trim();
              if (val) {
                stopCamera();
                onDetected(val);
                return;
              }
            } catch {
              // Fallback to jsQR below
            }
          }

          const canvas = canvasRef.current;
          if (canvas && activeVideo.videoWidth > 0 && activeVideo.videoHeight > 0) {
            canvas.width = activeVideo.videoWidth;
            canvas.height = activeVideo.videoHeight;
            const ctx = canvas.getContext("2d", { willReadFrequently: true });
            if (ctx) {
              ctx.drawImage(activeVideo, 0, 0, canvas.width, canvas.height);
              const imageData = ctx.getImageData(0, 0, canvas.width, canvas.height);
              const code = jsQR(imageData.data, imageData.width, imageData.height, {
                inversionAttempts: "dontInvert",
              });
              if (code?.data) {
                stopCamera();
                onDetected(code.data.trim());
                return;
              }
            }
          }
        }
        rafRef.current = requestAnimationFrame(scanFrame);
      };

      rafRef.current = requestAnimationFrame(scanFrame);
    } catch {
      stopCamera();
      setError(
        "카메라 권한을 확인해 주세요. 사진 업로드나 QR 주소 붙여넣기로도 바로 확인할 수 있어요.",
      );
    }
  }, [onDetected, stopCamera]);

  const handleFileUpload = useCallback(
    async (ev: ChangeEvent<HTMLInputElement>) => {
      const file = ev.target.files?.[0];
      ev.target.value = "";
      if (!file) return;
      setError(null);

      try {
        const url = URL.createObjectURL(file);
        const img = await new Promise<HTMLImageElement>((resolve, reject) => {
          const el = new Image();
          el.onload = () => resolve(el);
          el.onerror = () => reject(new Error("이미지를 불러오지 못했습니다."));
          el.src = url;
        });
        URL.revokeObjectURL(url);

        const canvas = document.createElement("canvas");
        const scale = Math.min(1, 1400 / Math.max(img.width, img.height, 1));
        canvas.width = Math.max(1, Math.round(img.width * scale));
        canvas.height = Math.max(1, Math.round(img.height * scale));
        const ctx = canvas.getContext("2d");
        if (!ctx) {
          setError("이미지 분석에 실패했습니다.");
          return;
        }
        ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
        const imageData = ctx.getImageData(0, 0, canvas.width, canvas.height);
        const decoded = jsQR(imageData.data, imageData.width, imageData.height, {
          inversionAttempts: "attemptBoth",
        });
        if (!decoded?.data) {
          setError(
            "사진에서 로또 QR 코드를 찾지 못했습니다. 정면으로 밝게 찍힌 사진을 선택해 주세요.",
          );
          return;
        }
        onDetected(decoded.data.trim());
      } catch {
        setError("QR 사진을 읽는 중 오류가 발생했습니다.");
      }
    },
    [onDetected],
  );

  return (
    <div className="space-y-3">
      {scanning ? (
        <div className="relative overflow-hidden rounded-2xl bg-black shadow-lg">
          <video ref={videoRef} playsInline muted className="aspect-[4/3] w-full object-cover" />
          <div className="pointer-events-none absolute inset-0 flex items-center justify-center">
            <div className="relative h-52 w-52 rounded-2xl border-2 border-white/80 shadow-[0_0_0_999px_rgba(0,0,0,0.42)]">
              <div className="guna-scan-line" />
            </div>
          </div>
          <div className="absolute right-3 bottom-3 left-3 flex items-center justify-between gap-2">
            <span className="rounded-full bg-black/65 px-3 py-1.5 text-xs font-medium text-white">
              복권 상단 QR을 네모 안에 맞춰주세요
            </span>
            <button
              type="button"
              onClick={stopCamera}
              className="inline-flex items-center gap-1.5 rounded-full bg-white px-3 py-1.5 text-xs font-bold text-[#191F28] shadow"
            >
              <StopCircle className="h-3.5 w-3.5" aria-hidden="true" />
              종료
            </button>
          </div>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
          <button type="button" onClick={startCamera} className="guna-btn-primary h-12 text-sm">
            <Camera className="h-4 w-4" aria-hidden="true" />
            카메라로 QR 찍기
          </button>
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            className="guna-btn-secondary h-12 text-sm"
          >
            <ImageUp className="h-4 w-4" aria-hidden="true" />
            사진에서 QR 불러오기
          </button>
        </div>
      )}

      <canvas ref={canvasRef} className="hidden" />
      <input
        ref={fileInputRef}
        type="file"
        accept="image/*"
        onChange={handleFileUpload}
        className="hidden"
      />

      {error && (
        <p
          role="alert"
          className="rounded-xl border border-amber-500/30 bg-[var(--warning-soft)] px-3.5 py-2.5 text-xs font-medium text-amber-800 dark:text-amber-200"
        >
          {error}
        </p>
      )}
    </div>
  );
}
