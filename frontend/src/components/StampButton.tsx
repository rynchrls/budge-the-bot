import type { ButtonHTMLAttributes } from 'react';

interface StampButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  size: 'play' | 'send' | 'again';
}

/** The one button to press on a screen. Never show two at once. */
export function StampButton({ size, className = '', type = 'button', ...rest }: StampButtonProps) {
  return <button type={type} className={`btb-stamp btb-stamp--${size} ${className}`} {...rest} />;
}
