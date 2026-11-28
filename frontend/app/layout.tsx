import type { Metadata } from "next";
import "@fontsource-variable/inter";
import "@fontsource-variable/space-grotesk";
import "@xyflow/react/dist/style.css";
import "./globals.css";
export const metadata: Metadata = {title:"LegacyLift — Evidence-first modernization",description:"Modernize with evidence, not assumptions."};
export default function Layout({children}:{children:React.ReactNode}) {return <html lang="en"><body>{children}</body></html>}