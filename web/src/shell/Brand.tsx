/** The logo: an R whose counter is a lens, with the handle in coral. The solid stem beside it is the bound. */
export const LogoMark = ({ size = 28 }: { size?: number }) => (
  <svg className="logo-mark" width={size} height={size} viewBox="4 3.4 23.4 26" aria-hidden="true">
    <path fill="currentColor" fillRule="evenodd" d="M6 4h12.4a8.7 8.7 0 0 1 0 17.4h-7.9V28.2a.8.8 0 0 1-.8.8H6a.8.8 0 0 1-.8-.8V4.8A.8.8 0 0 1 6 4Zm12.2 4.1a4.6 4.6 0 1 0 0 9.2 4.6 4.6 0 0 0 0-9.2Z" />
    <path className="logo-handle" d="m17.6 23.3 3.7-3.3a.7.7 0 0 1 1 .06l4.7 5.3a.7.7 0 0 1-.06 1L23.2 29a.7.7 0 0 1-1-.06l-4.7-4.6a.7.7 0 0 1 .1-1.04Z" />
  </svg>
);

export const Logo = () => <span className="logo"><LogoMark size={26} /><span>ReviewBound</span></span>;
