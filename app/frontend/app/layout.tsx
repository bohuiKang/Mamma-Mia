"use client";

import React from "react";
import { Geist, Geist_Mono } from "next/font/google";
import { Analytics } from "@vercel/analytics/next";
import "./globals.css";
import { MainNav } from "@/components/sidebar/main-nav";
import { usePathname } from "next/navigation";
import { AuthWrapper } from "@/components/auth/auth-wrapper";
import { Toaster } from "@/components/ui/toaster";

const geistSans = Geist({ subsets: ["latin"] });
const geistMono = Geist_Mono({ subsets: ["latin"] });

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  const pathname = usePathname();

  const isLoginPage = pathname === "/login";
  const isPopupPage = pathname.startsWith("/popup");
  const noNav = isLoginPage || isPopupPage;

  return (
    <html lang="ko" className="dark">
      <body className={`${geistSans.className} antialiased bg-[#020617] text-slate-100 h-screen overflow-hidden`}>
        <AuthWrapper>
          {noNav ? (
            children
          ) : (
            <div className="flex h-full w-full">
              <MainNav />
              <div className="flex-1 relative overflow-hidden flex flex-col min-h-0">
                {children}
              </div>
            </div>
          )}
        </AuthWrapper>
        <Analytics />
        <Toaster />
      </body>
    </html>
  );
}
