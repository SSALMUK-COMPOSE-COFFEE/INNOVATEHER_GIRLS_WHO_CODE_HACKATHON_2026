import { useEffect, useRef, useState, type PointerEvent } from "react";

function useFitTextarea(value: string) {
  const ref = useRef<HTMLTextAreaElement>(null);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const fit = () => {
      el.style.height = "auto";
      const border = el.offsetHeight - el.clientHeight;
      el.style.height = `${el.scrollHeight + border}px`;
    };
    fit();
    const parent = el.parentElement;
    if (!parent || typeof ResizeObserver === "undefined") return;
    let width = parent.getBoundingClientRect().width;
    const observer = new ResizeObserver((entries) => {
      const next = entries[0]?.contentRect.width ?? 0;
      if (next === width) return;
      width = next;
      fit();
    });
    observer.observe(parent);
    return () => observer.disconnect();
  }, [value]);
  return ref;
}

export function AutoTextarea({
  value,
  onChange,
  label,
  maxLength,
  spellCheck = false,
}: {
  value: string;
  onChange: (value: string) => void;
  label?: string;
  maxLength?: number;
  spellCheck?: boolean;
}) {
  const ref = useFitTextarea(value);
  return (
    <textarea
      ref={ref}
      className="auto-size"
      rows={1}
      value={value}
      maxLength={maxLength}
      spellCheck={spellCheck}
      aria-label={label}
      onChange={(event) => onChange(event.target.value)}
    />
  );
}

function usePeek(hide: boolean) {
  const [pinned, setPinned] = useState(false);
  const [holding, setHolding] = useState(false);
  const downAt = useRef(0);

  useEffect(() => {
    if (!hide) {
      setPinned(false);
      setHolding(false);
    }
  }, [hide]);

  const blurred = hide && !pinned && !holding;
  const cover = hide && !pinned;

  function pointerDown(event: PointerEvent<HTMLButtonElement>) {
    downAt.current = Date.now();
    setHolding(true);
    event.currentTarget.setPointerCapture(event.pointerId);
  }

  function pointerUp() {
    setHolding(false);
  }

  function click() {
    const elapsed = downAt.current === 0 ? 0 : Date.now() - downAt.current;
    downAt.current = 0;
    if (elapsed > 500) return;
    setPinned(true);
  }

  return { pinned, setPinned, blurred, cover, pointerDown, pointerUp, click };
}

function Cover({
  label,
  onPointerDown,
  onPointerUp,
  onClick,
}: {
  label: string;
  onPointerDown: (event: PointerEvent<HTMLButtonElement>) => void;
  onPointerUp: () => void;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      className="sensitive-cover"
      aria-label={label}
      onPointerDown={onPointerDown}
      onPointerUp={onPointerUp}
      onPointerCancel={onPointerUp}
      onClick={onClick}
      onContextMenu={(event) => event.preventDefault()}
    >
      <span className="show-hint">Show</span>
    </button>
  );
}

export function SensitiveTextarea({
  value,
  onChange,
  label,
  hide,
  rows = 1,
  spellCheck = false,
}: {
  value: string;
  onChange: (value: string) => void;
  label: string;
  hide: boolean;
  rows?: number;
  spellCheck?: boolean;
}) {
  const peek = usePeek(hide);
  const ref = useFitTextarea(value);

  useEffect(() => {
    if (peek.pinned && hide) ref.current?.focus();
  }, [peek.pinned, hide]);

  return (
    <div className="sensitive">
      <textarea
        ref={ref}
        className={peek.blurred ? "blurred message-text auto-size" : "message-text auto-size"}
        rows={rows}
        value={value}
        spellCheck={spellCheck}
        autoComplete="off"
        aria-label={label}
        aria-hidden={peek.cover ? true : undefined}
        tabIndex={peek.cover ? -1 : undefined}
        readOnly={peek.cover}
        onChange={(event) => onChange(event.target.value)}
      />
      {peek.cover && (
        <Cover
          label={`Show ${label}`}
          onPointerDown={peek.pointerDown}
          onPointerUp={peek.pointerUp}
          onClick={peek.click}
        />
      )}
      {hide && peek.pinned && (
        <button type="button" className="text-button" onClick={() => peek.setPinned(false)}>
          Hide again
        </button>
      )}
    </div>
  );
}

export function SensitiveText({ text, hide, label }: { text: string; hide: boolean; label: string }) {
  const peek = usePeek(hide);
  return (
    <div className="sensitive">
      <p className={peek.blurred ? "blurred message-text" : "message-text"} aria-hidden={peek.cover ? true : undefined}>
        {text}
      </p>
      {peek.cover && (
        <Cover
          label={`Show ${label}`}
          onPointerDown={peek.pointerDown}
          onPointerUp={peek.pointerUp}
          onClick={peek.click}
        />
      )}
      {hide && peek.pinned && (
        <button type="button" className="text-button" onClick={() => peek.setPinned(false)}>
          Hide again
        </button>
      )}
    </div>
  );
}

export function SensitiveImage({ src, alt, hide }: { src: string; alt: string; hide: boolean }) {
  const peek = usePeek(hide);
  return (
    <div className="sensitive">
      <img src={src} alt={peek.blurred ? "" : alt} className={peek.blurred ? "blurred" : undefined} aria-hidden={peek.blurred ? true : undefined} />
      {peek.cover && (
        <Cover label="Show screenshot" onPointerDown={peek.pointerDown} onPointerUp={peek.pointerUp} onClick={peek.click} />
      )}
      {hide && peek.pinned && (
        <button type="button" className="text-button" onClick={() => peek.setPinned(false)}>
          Hide again
        </button>
      )}
    </div>
  );
}
