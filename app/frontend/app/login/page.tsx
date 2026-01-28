"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { useAuthStore } from "@/lib/auth-store";
import { ShieldCheck, Loader2 } from "lucide-react";
import Image from "next/image";
import api from "@/lib/api";

export default function LoginPage() {
    const router = useRouter();
    const { login } = useAuthStore();
    const [username, setUsername] = useState("admin");
    const [password, setPassword] = useState("admin123");
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState("");

    const handleLogin = async (e: React.FormEvent) => {
        e.preventDefault();
        setLoading(true);
        setError("");

        try {
            const formData = new URLSearchParams();
            formData.append("username", username);
            formData.append("password", password);

            const res: any = await api.post('/api/v1/auth/login', formData, {
                headers: { 'Content-Type': 'application/x-www-form-urlencoded' }
            });

            const { access_token, user } = res;
            localStorage.setItem('access_token', access_token);
            localStorage.setItem('user', JSON.stringify(user));

            login(user, access_token);
            router.push("/");
        } catch (err: any) {
            const detail = err.response?.data?.detail;
            let errorMessage = "사용자 이름 또는 비밀번호가 잘못되었습니다.";

            if (typeof detail === 'string') {
                errorMessage = detail;
            } else if (Array.isArray(detail)) {
                errorMessage = detail.map(d => d.msg).join(', ');
            }

            setError(errorMessage);
        } finally {
            setLoading(false);
        }
    };

    return (
        <div className="min-h-screen flex items-center justify-center bg-[#020617] p-4 relative overflow-hidden">
            <div className="absolute top-0 -left-4 w-72 h-72 bg-orange-600 rounded-full mix-blend-multiply filter blur-3xl opacity-20 animate-blob"></div>
            <div className="absolute top-0 -right-4 w-72 h-72 bg-blue-600 rounded-full mix-blend-multiply filter blur-3xl opacity-20 animate-blob animation-delay-2000"></div>
            <div className="absolute -bottom-8 left-20 w-72 h-72 bg-indigo-600 rounded-full mix-blend-multiply filter blur-3xl opacity-20 animate-blob animation-delay-4000"></div>

            <div className="w-full max-w-md z-10">
                <div className="bg-slate-900/60 backdrop-blur-2xl border border-slate-800 rounded-3xl p-10 shadow-2xl">
                    <div className="flex flex-col items-center mb-10">
                        <div className="relative w-32 h-32 mb-6">
                            <div className="absolute inset-0 bg-orange-500 rounded-2xl blur-2xl opacity-30 animate-pulse"></div>
                            <Image
                                src="/logo.png"
                                alt="Logo"
                                width={300}
                                height={300}
                                className="relative rounded-2xl shadow-xl"
                            />
                        </div>
                        <h1 className="text-3xl font-bold text-white tracking-tight text-center">미아 탐색 시스템</h1>
                        <p className="text-slate-400 mt-2 text-center text-sm">AIoT 지능형 미아 탐색 관제 시스템</p>
                    </div>

                    <form onSubmit={handleLogin} className="space-y-6">
                        <div className="space-y-2">
                            <label className="block text-xs font-semibold text-slate-400 uppercase tracking-wider ml-1">사용자 ID</label>
                            <input
                                type="text"
                                value={username}
                                onChange={(e) => setUsername(e.target.value)}
                                required
                                className="w-full bg-slate-800/50 border border-slate-700 rounded-2xl px-5 py-4 text-white focus:outline-none focus:ring-2 focus:ring-orange-500/50 focus:border-orange-500 transition-all placeholder:text-slate-600"
                                placeholder="아이디를 입력하세요"
                            />
                        </div>

                        <div className="space-y-2">
                            <label className="block text-xs font-semibold text-slate-400 uppercase tracking-wider ml-1">비밀번호</label>
                            <input
                                type="password"
                                value={password}
                                onChange={(e) => setPassword(e.target.value)}
                                required
                                className="w-full bg-slate-800/50 border border-slate-700 rounded-2xl px-5 py-4 text-white focus:outline-none focus:ring-2 focus:ring-orange-500/50 focus:border-orange-500 transition-all placeholder:text-slate-600"
                                placeholder="••••••••"
                            />
                        </div>

                        {error && (
                            <div className="bg-red-500/10 border border-red-500/20 text-red-500 px-4 py-3 rounded-2xl text-sm flex items-center gap-2">
                                <ShieldCheck className="w-4 h-4" />
                                {error}
                            </div>
                        )}

                        <button
                            type="submit"
                            disabled={loading}
                            className="w-full bg-gradient-to-r from-orange-600 to-orange-500 hover:from-orange-500 hover:to-orange-400 disabled:opacity-50 text-white font-bold py-4 rounded-2xl shadow-lg shadow-orange-500/20 transition-all flex items-center justify-center gap-2 transform active:scale-[0.98]"
                        >
                            {loading ? <Loader2 className="w-5 h-5 animate-spin" /> : "로그인"}
                        </button>
                    </form>

                    <div className="mt-10 pt-8 border-t border-slate-800 text-center">
                        <p className="text-slate-500 text-[10px] leading-relaxed">
                            &copy; 2026 Mamma Mia. All rights reserved.<br />
                            Security Level: PoC Authorization Required
                        </p>
                    </div>
                </div>
            </div>
        </div>
    );
}
