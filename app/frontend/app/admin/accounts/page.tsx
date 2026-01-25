"use client";

import { useState } from "react";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { UserPlus, UserMinus, Shield, Key, MoreVertical } from "lucide-react";
import {
    DropdownMenu,
    DropdownMenuContent,
    DropdownMenuItem,
    DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";

const MOCK_USERS = [
    { id: 1, username: "admin", roles: "admin,operator", status: "active", createdAt: "2026-01-01" },
    { id: 2, username: "operator_01", roles: "operator", status: "active", createdAt: "2026-01-10" },
    { id: 3, username: "operator_02", roles: "operator", status: "active", createdAt: "2026-01-15" },
    { id: 4, username: "viewer_restricted", roles: "viewer", status: "inactive", createdAt: "2026-01-20" },
];

export default function AccountManagementPage() {
    const [users, _setUsers] = useState(MOCK_USERS);

    return (
        <div className="p-8 h-full overflow-y-auto bg-slate-950 text-slate-100">
            <div className="max-w-6xl mx-auto space-y-8">
                <header className="flex items-center justify-between">
                    <div>
                        <h1 className="text-3xl font-bold tracking-tight text-white">계정 관리</h1>
                        <p className="text-slate-400 mt-1">시스템 접근 권한을 가진 사용자를 관리합니다.</p>
                    </div>
                    <Button className="bg-orange-500 hover:bg-orange-600 gap-2 rounded-2xl font-bold">
                        <UserPlus className="w-4 h-4" />
                        사용자 생성
                    </Button>
                </header>

                <div className="grid grid-cols-1 md:grid-cols-4 gap-6">
                    <div className="bg-slate-900 border border-slate-800 rounded-[32px] p-8 shadow-xl">
                        <p className="text-sm text-slate-500 font-medium">전체 사용자</p>
                        <p className="text-3xl font-bold text-white mt-2">{users.length}명</p>
                    </div>
                    <div className="bg-slate-900 border border-slate-800 rounded-[32px] p-8 shadow-xl">
                        <p className="text-sm text-slate-500 font-medium">관리자(Admin)</p>
                        <p className="text-3xl font-bold text-orange-500 mt-2">1명</p>
                    </div>
                    <div className="bg-slate-900 border border-slate-800 rounded-[32px] p-8 shadow-xl">
                        <p className="text-sm text-slate-500 font-medium">활성 계정</p>
                        <p className="text-3xl font-bold text-green-500 mt-2">{users.filter(u => u.status === "active").length}명</p>
                    </div>
                    <div className="bg-slate-900 border border-slate-800 rounded-[32px] p-8 shadow-xl">
                        <p className="text-sm text-slate-500 font-medium">비활성 계정</p>
                        <p className="text-3xl font-bold text-slate-500 mt-2">{users.filter(u => u.status !== "active").length}명</p>
                    </div>
                </div>

                <div className="bg-slate-900 border border-slate-800 rounded-[32px] shadow-2xl overflow-hidden">
                    <Table>
                        <TableHeader className="bg-slate-800/50">
                            <TableRow className="hover:bg-transparent border-slate-800">
                                <TableHead className="text-slate-300 font-semibold h-14 pl-10">사용자명</TableHead>
                                <TableHead className="text-slate-300 font-semibold">권한</TableHead>
                                <TableHead className="text-slate-300 font-semibold">상태</TableHead>
                                <TableHead className="text-slate-300 font-semibold">생성일</TableHead>
                                <TableHead className="text-slate-300 font-semibold text-right pr-10">작업</TableHead>
                            </TableRow>
                        </TableHeader>
                        <TableBody>
                            {users.map((user) => (
                                <TableRow key={user.id} className="border-slate-800 hover:bg-slate-800/30 transition-colors h-20">
                                    <TableCell className="pl-10">
                                        <div className="flex items-center gap-4">
                                            <div className="w-10 h-10 rounded-2xl bg-gradient-to-br from-indigo-500 to-indigo-700 flex items-center justify-center font-bold text-white shadow-lg">
                                                {user.username[0].toUpperCase()}
                                            </div>
                                            <span className="font-bold text-slate-100 text-base">{user.username}</span>
                                        </div>
                                    </TableCell>
                                    <TableCell>
                                        <div className="flex gap-1.5 flex-wrap">
                                            {user.roles.split(',').map(role => (
                                                <Badge key={role} variant="outline" className="bg-indigo-500/10 border-indigo-500/20 text-indigo-400 text-[10px] px-2.5 py-0.5 rounded-full uppercase font-bold tracking-wider">
                                                    {role}
                                                </Badge>
                                            ))}
                                        </div>
                                    </TableCell>
                                    <TableCell>
                                        <Badge className={
                                            user.status === "active" ? "bg-green-500/10 text-green-500 border-green-500/20" :
                                                "bg-slate-500/10 text-slate-500 border-slate-500/20"
                                        }>
                                            {user.status === "active" ? "활성" : "비활성"}
                                        </Badge>
                                    </TableCell>
                                    <TableCell className="text-slate-500 text-sm font-medium">
                                        {user.createdAt}
                                    </TableCell>
                                    <TableCell className="text-right pr-10">
                                        <DropdownMenu>
                                            <DropdownMenuTrigger asChild>
                                                <Button variant="ghost" size="icon" className="text-slate-500 hover:text-white rounded-xl">
                                                    <MoreVertical className="w-5 h-5" />
                                                </Button>
                                            </DropdownMenuTrigger>
                                            <DropdownMenuContent align="end" className="bg-slate-900 border-slate-800 text-slate-300 rounded-2xl p-2 w-48 shadow-2xl">
                                                <DropdownMenuItem className="focus:bg-slate-800 focus:text-white cursor-pointer rounded-xl h-10 px-3">
                                                    <Key className="w-4 h-4 mr-3" />
                                                    비밀번호 초기화
                                                </DropdownMenuItem>
                                                <DropdownMenuItem className="focus:bg-slate-800 focus:text-white cursor-pointer rounded-xl h-10 px-3">
                                                    <Shield className="w-4 h-4 mr-3" />
                                                    권한 변경
                                                </DropdownMenuItem>
                                                <DropdownMenuItem className="focus:bg-red-500/10 focus:text-red-500 text-red-400 cursor-pointer rounded-xl h-10 px-3 mt-1">
                                                    <UserMinus className="w-4 h-4 mr-3" />
                                                    계정 삭제
                                                </DropdownMenuItem>
                                            </DropdownMenuContent>
                                        </DropdownMenu>
                                    </TableCell>
                                </TableRow>
                            ))}
                        </TableBody>
                    </Table>
                </div>
            </div>
        </div>
    );
}
