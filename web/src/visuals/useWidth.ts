import { useLayoutEffect, useRef, useState } from "react";
import { onResize } from "./ink";

/** The width of a box, so a drawing can use real pixels. Zero until it is measured. */
export function useWidth<T extends HTMLElement>() {
  const box = useRef<T>(null), [width, setWidth] = useState(0);
  useLayoutEffect(() => {
    const element = box.current;
    if (!element) return;
    const measure = () => setWidth(element.clientWidth);
    measure();
    return onResize(element, measure);
  }, []);
  return [box, width] as const;
}
