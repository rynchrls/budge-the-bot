import { useLayoutEffect, useRef, type ReactNode } from 'react';

const GLIDE_MS = 220;

const position = (g: SVGGElement) => new DOMMatrix(getComputedStyle(g).transform);

/**
 * A group with a looping movement. When the movement changes, he glides from where he is
 * into the next one. A plain CSS change would make him jump, because it starts from zero.
 *
 * The glide has its own group, because two movements on one group stop the phone's
 * graphics chip from running the loop by itself.
 */
export function Moving({ animation, origin, children }: { animation: string; origin?: string; children: ReactNode }) {
  const glide = useRef<SVGGElement>(null);
  const loop = useRef<SVGGElement>(null);
  const glideNow = useRef<Animation | null>(null);

  useLayoutEffect(() => {
    const outer = glide.current!, inner = loop.current!;
    const before = position(outer).multiply(position(inner));
    glideNow.current?.cancel();
    inner.style.animation = animation;
    // What is missing between the start of the new movement and where he was
    const gap = before.multiply(position(inner).inverse());
    if (gap.isIdentity) return;
    glideNow.current = outer.animate([{ transform: gap.toString() }, { transform: 'none' }], { duration: GLIDE_MS, easing: 'ease-out' });
  }, [animation]);

  const style = { transformOrigin: origin };
  return <g ref={glide} style={style}><g ref={loop} style={style}>{children}</g></g>;
}
