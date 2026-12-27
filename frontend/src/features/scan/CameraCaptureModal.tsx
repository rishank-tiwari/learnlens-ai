import { useEffect, useRef, useState } from "react";
import { Camera, VideoOff } from "lucide-react";
import { Button, Modal } from "@/components/ui";

export interface CameraCaptureModalProps {
  open: boolean;
  onClose: () => void;
  onCapture: (file: File, previewUrl: string) => void;
}

export function CameraCaptureModal({
  open,
  onClose,
  onCapture,
}: CameraCaptureModalProps) {
  const videoRef = useRef<HTMLVideoElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const [cameraError, setCameraError] = useState<string | null>(null);
  const [ready, setReady] = useState(false);

  const stopStream = () => {
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
    setReady(false);
  };

  useEffect(() => {
    if (!open) {
      stopStream();
      setCameraError(null);
      return;
    }

    if (
      typeof navigator === "undefined" ||
      !navigator.mediaDevices ||
      !navigator.mediaDevices.getUserMedia
    ) {
      setCameraError(
        "Your browser or device does not support live camera capture. Please upload worksheet photos or PDFs instead."
      );
      return;
    }

    let cancelled = false;
    setCameraError(null);

    navigator.mediaDevices
      .getUserMedia({ video: { facingMode: "environment" }, audio: false })
      .then((stream) => {
        if (cancelled) {
          stream.getTracks().forEach((track) => track.stop());
          return;
        }
        streamRef.current = stream;
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
          setReady(true);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setCameraError(
            "Camera access was blocked or unavailable. Allow camera permission in your browser, or upload worksheet photos instead."
          );
        }
      });

    return () => {
      cancelled = true;
      stopStream();
    };
  }, [open]);

  const handleSnap = () => {
    const video = videoRef.current;
    if (!video || !ready) return;

    const canvas = document.createElement("canvas");
    canvas.width = video.videoWidth || 1280;
    canvas.height = video.videoHeight || 960;
    const context = canvas.getContext("2d");
    if (!context) return;

    context.drawImage(video, 0, 0, canvas.width, canvas.height);
    canvas.toBlob(
      (blob) => {
        if (!blob) return;
        const timestamp = new Date().toISOString().replace(/[:.]/g, "-");
        const file = new File([blob], `worksheet-capture-${timestamp}.jpg`, {
          type: "image/jpeg",
        });
        const previewUrl = URL.createObjectURL(blob);
        onCapture(file, previewUrl);
        stopStream();
        onClose();
      },
      "image/jpeg",
      0.92
    );
  };

  return (
    <Modal
      open={open}
      onClose={() => {
        stopStream();
        onClose();
      }}
      title="Capture worksheet photo"
      description="Hold the printed sheet flat in good lighting so all four corners are visible."
      size="lg"
      footer={
        <>
          <Button
            variant="outline"
            onClick={() => {
              stopStream();
              onClose();
            }}
          >
            Close
          </Button>
          <Button
            onClick={handleSnap}
            disabled={!ready || Boolean(cameraError)}
            leftIcon={<Camera className="h-4 w-4" />}
          >
            Capture sheet
          </Button>
        </>
      }
    >
      {cameraError ? (
        <div className="flex flex-col items-center justify-center rounded-xl border border-butter-border bg-butter-soft px-6 py-12 text-center">
          <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-full bg-white text-butter-ink border border-butter-border rounded-2xl">
            <VideoOff className="h-5 w-5" aria-hidden="true" />
          </div>
          <p className="text-sm font-semibold text-ink">Camera unavailable</p>
          <p className="mt-1.5 max-w-md text-xs leading-relaxed text-ink-secondary">
            {cameraError}
          </p>
        </div>
      ) : (
        <div className="overflow-hidden rounded-xl border border-line bg-ink">
          <video
            ref={videoRef}
            autoPlay
            playsInline
            muted
            className="aspect-[4/3] w-full object-cover"
          />
        </div>
      )}
    </Modal>
  );
}