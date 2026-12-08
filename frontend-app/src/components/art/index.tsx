import logo from "../../assets/causyx-logo.png";

/** The Causyx logo. */
export function Logo({ size = 28 }: { size?: number }) {
  return <img src={logo} width={size} height={size} alt="Causyx" className="logo-img" style={{ borderRadius: size * 0.23 }} />;
}
