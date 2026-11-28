import type { Metadata } from "next";
import "@fontsource-variable/jetbrains-mono";
import "@fontsource-variable/space-grotesk";
import "@fontsource-variable/inter";
import "@xyflow/react/dist/style.css";
import "./globals.css";
export const metadata: Metadata = {title:"LegacyLift — Evidence-first modernization",description:"Transform decades of business logic into modern, reliable applications without losing what matters."};
export default function Layout({children}:{children:React.ReactNode}) {return <html lang="en"><body>{children}</body></html>}