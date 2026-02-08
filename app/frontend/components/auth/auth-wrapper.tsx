"use client";

import React, { useEffect, useState } from "react";
import { useAuthStore } from "@/lib/auth-store";
import { usePathname, useRouter } from "next/navigation";

export function AuthWrapper({
  children,
}: {
  children: React.ReactNode;
}) {
  const { isAuthenticated, login } = useAuthStore();
  const pathname = usePathname();
  const router = useRouter();
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setMounted(true);

    const storedToken = localStorage.getItem('access_token');
    const storedUser = localStorage.getItem('user');
    if (storedToken && storedUser && !isAuthenticated) {
      try {
        login(JSON.parse(storedUser), storedToken);
      } catch (e) {
        console.error("Auth restoration failed", e);
      }
    }
  }, [isAuthenticated, login]);

  useEffect(() => {
    if (mounted && !isAuthenticated && pathname !== "/login") {
      router.push("/login");
    }
    if (mounted && isAuthenticated && pathname === "/login") {
      router.push("/");
    }
  }, [mounted, isAuthenticated, pathname, router]);

  // Always render children to ensure layout structure is present.
  // The redirection logic will handle showing/hiding content or navigating.
  return <>{children}</>;
}
