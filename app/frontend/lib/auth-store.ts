"use client";

import { create } from "zustand";
import { persist } from "zustand/middleware";

export interface User {
    id: number;
    username: string;
    roles: string[]; // Updated to array
}

interface AuthStore {
    user: User | null;
    token: string | null;
    isAuthenticated: boolean;
    isAdmin: boolean;

    login: (user: User, token: string) => void;
    logout: () => void;
}

export const useAuthStore = create<AuthStore>()(
    persist(
        (set) => ({
            user: null,
            token: null,
            isAuthenticated: false,
            isAdmin: false,

            login: (user, token) => set({
                user,
                token,
                isAuthenticated: true,
                isAdmin: Array.isArray(user.roles)
                    ? user.roles.includes('admin')
                    : (typeof (user.roles as any) === 'string'
                        ? (user.roles as any).split(',').includes('admin')
                        : false)
            }),
            logout: () => {
                set({
                    user: null,
                    token: null,
                    isAuthenticated: false,
                    isAdmin: false
                });
                localStorage.removeItem('access_token');
                localStorage.removeItem('user');
            },
        }),
        {
            name: "mia-search-auth",
        }
    )
);
