"use client";

import { useState, useEffect, useCallback } from "react";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { UserPlus, UserMinus, Shield, Key, MoreVertical, Loader, AlertTriangle, Copy, Check, Power } from "lucide-react";

import {
    DropdownMenu,
    DropdownMenuContent,
    DropdownMenuItem,
    DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import {
    AlertDialog,
    AlertDialogAction,
    AlertDialogCancel,
    AlertDialogContent,
    AlertDialogDescription,
    AlertDialogFooter,
    AlertDialogHeader,
    AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import api from "@/lib/api";
import { CreateUserDialog } from "@/components/admin/accounts/create-user-dialog";
import { useToast } from "@/components/ui/use-toast";

type User = {
    id: number;
    username: string;
    roles: string[];
    status: 'active' | 'inactive';
    is_active: boolean;
    created_at: string;
};

export default function AccountManagementPage() {
    const [users, setUsers] = useState<User[]>([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);
    const [isCreateDialogOpen, setIsCreateDialogOpen] = useState(false);
    const [userToDelete, setUserToDelete] = useState<User | null>(null);
    const [isDeleting, setIsDeleting] = useState(false);
    const [userToResetPassword, setUserToResetPassword] = useState<User | null>(null);
    const [tempPassword, setTempPassword] = useState<string | null>(null);
    const [copied, setCopied] = useState(false);
    const [isResetting, setIsResetting] = useState(false);
    const { toast } = useToast();

    const fetchUsers = useCallback(async () => {
        try {
            setLoading(true);
            const response: any = await api.get("/api/v1/admin/users");
            // Map the API response to include the 'status' field based on 'is_active'
            const processedUsers = (response.items || response).map((user: any) => ({
                ...user,
                status: user.is_active ? 'active' : 'inactive'
            }));
            setUsers(processedUsers);
            setError(null);
        } catch (err) {
            setError("사용자 목록을 불러오는 데 실패했습니다.");
            console.error(err);
        } finally {
            setLoading(false);
        }
    }, []);

    useEffect(() => {
        fetchUsers();
    }, [fetchUsers]);

    const handleDeleteUser = async () => {
        if (!userToDelete) return;
        setIsDeleting(true);
        try {
            await api.delete(`/api/v1/admin/users/${userToDelete.id}`);
            toast({ title: "성공", description: `사용자 '${userToDelete.username}' 계정을 삭제했습니다.` });
            await fetchUsers();
            setUserToDelete(null);
        } catch (err) {
            toast({ variant: "destructive", title: "오류", description: "계정 삭제에 실패했습니다." });
            console.error("Failed to delete user", err);
        } finally {
            setIsDeleting(false);
        }
    };

    const handleResetPassword = async () => {
        if (!userToResetPassword) return;
        setIsResetting(true);
        try {
            const response: any = await api.post(`/api/v1/admin/users/${userToResetPassword.id}/reset-password`);
            setTempPassword(response.new_password);
            toast({ title: "성공", description: "비밀번호가 초기화되었습니다." });
            // Keep userToResetPassword to show in the success dialog
        } catch (err) {
            toast({ variant: "destructive", title: "오류", description: "비밀번호 초기화에 실패했습니다." });
            console.error("Failed to reset password", err);
        } finally {
            setIsResetting(false);
        }
    };

    const copyToClipboard = () => {
        if (!tempPassword) return;
        navigator.clipboard.writeText(tempPassword);
        setCopied(true);
        setTimeout(() => setCopied(false), 2000);
    };

    const handleToggleStatus = async (user: User) => {
        if (user.username === 'admin') {
            toast({ variant: "destructive", title: "권한 오류", description: "관리자 계정은 비활성화할 수 없습니다." });
            return;
        }
        const newStatus = user.status === 'active' ? 'inactive' : 'active';
        try {
            await api.patch(`/api/v1/admin/users/${user.id}`, { is_active: (newStatus === 'active') });
            toast({
                title: "성공",
                description: `사용자 '${user.username}'의 상태를 ${newStatus === 'active' ? '활성' : '비활성'}으로 변경했습니다.`
            });
            await fetchUsers();
        } catch (err) {
            toast({ variant: "destructive", title: "오류", description: "상태 변경에 실패했습니다." });
            console.error("Failed to toggle user status", err);
        }
    };

    const adminCount = users.filter(u => u.roles.includes('admin')).length;
    const activeUserCount = users.filter(u => u.status === 'active').length;
    const inactiveUserCount = users.filter(u => u.status !== 'active').length;

    return (
        <>
            <div className="p-8 h-full overflow-y-auto bg-slate-950 text-slate-100">
                <div className="max-w-6xl mx-auto space-y-8">
                    <header className="flex items-center justify-between">
                        <div>
                            <h1 className="text-3xl font-bold tracking-tight text-white">계정 관리</h1>
                            <p className="text-slate-400 mt-1">시스템 접근 권한을 가진 사용자를 관리합니다.</p>
                        </div>
                        <Button
                            onClick={() => setIsCreateDialogOpen(true)}
                            className="bg-orange-500 hover:bg-orange-600 gap-2 rounded-2xl font-bold"
                        >
                            <UserPlus className="w-4 h-4" />
                            사용자 생성
                        </Button>
                    </header>

                    <div className="grid grid-cols-1 md:grid-cols-4 gap-6">
                        <div className="bg-slate-900 border border-slate-800 rounded-[32px] p-8 shadow-xl">
                            <p className="text-sm text-slate-500 font-medium">전체 사용자</p>
                            <p className="text-3xl font-bold text-white mt-2">{loading ? '-' : `${users.length}명`}</p>
                        </div>
                        <div className="bg-slate-900 border border-slate-800 rounded-[32px] p-8 shadow-xl">
                            <p className="text-sm text-slate-500 font-medium">관리자(Admin)</p>
                            <p className="text-3xl font-bold text-orange-500 mt-2">{loading ? '-' : `${adminCount}명`}</p>
                        </div>
                        <div className="bg-slate-900 border border-slate-800 rounded-[32px] p-8 shadow-xl">
                            <p className="text-sm text-slate-500 font-medium">활성 계정</p>
                            <p className="text-3xl font-bold text-green-500 mt-2">{loading ? '-' : `${activeUserCount}명`}</p>
                        </div>
                        <div className="bg-slate-900 border border-slate-800 rounded-[32px] p-8 shadow-xl">
                            <p className="text-sm text-slate-500 font-medium">비활성 계정</p>
                            <p className="text-3xl font-bold text-slate-500 mt-2">{loading ? '-' : `${inactiveUserCount}명`}</p>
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
                                {loading ? (
                                    <TableRow>
                                        <TableCell colSpan={5} className="h-60 text-center">
                                            <div className="flex justify-center items-center gap-2 text-slate-500">
                                                <Loader className="w-5 h-5 animate-spin" />
                                                <span>사용자 목록을 불러오는 중...</span>
                                            </div>
                                        </TableCell>
                                    </TableRow>
                                ) : error ? (
                                    <TableRow>
                                        <TableCell colSpan={5} className="h-60 text-center">
                                            <div className="flex flex-col justify-center items-center gap-4 text-red-500">
                                                <AlertTriangle className="w-8 h-8" />
                                                <span className="font-bold">{error}</span>
                                            </div>
                                        </TableCell>
                                    </TableRow>
                                ) : (
                                    users.map((user) => (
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
                                                    {user.roles.map(role => (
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
                                                {new Date(user.created_at).toLocaleDateString("ko-KR")}
                                            </TableCell>
                                            <TableCell className="text-right pr-10">
                                                <DropdownMenu>
                                                    <DropdownMenuTrigger asChild>
                                                        <Button variant="ghost" size="icon" className="text-slate-500 hover:text-white rounded-xl">
                                                            <MoreVertical className="w-5 h-5" />
                                                        </Button>
                                                    </DropdownMenuTrigger>
                                                    <DropdownMenuContent align="end" className="bg-slate-900 border-slate-800 text-slate-300 rounded-2xl p-2 w-48 shadow-2xl">
                                                        <DropdownMenuItem
                                                            onClick={() => setUserToResetPassword(user)}
                                                            className="focus:bg-slate-800 focus:text-white cursor-pointer rounded-xl h-10 px-3"
                                                        >
                                                            <Key className="w-4 h-4 mr-3" />
                                                            비밀번호 초기화
                                                        </DropdownMenuItem>

                                                        {user.username !== 'admin' && (
                                                            <>
                                                                <DropdownMenuItem
                                                                    onClick={() => handleToggleStatus(user)}
                                                                    className="focus:bg-slate-800 focus:text-white cursor-pointer rounded-xl h-10 px-3"
                                                                >
                                                                    <Power className="w-4 h-4 mr-3" />
                                                                    {user.status === 'active' ? '계정 비활성화' : '계정 활성화'}
                                                                </DropdownMenuItem>
                                                                <DropdownMenuItem
                                                                    onClick={() => setUserToDelete(user)}
                                                                    className="focus:bg-red-500/10 focus:text-red-500 text-red-400 cursor-pointer rounded-xl h-10 px-3 mt-1"
                                                                >
                                                                    <UserMinus className="w-4 h-4 mr-3" />
                                                                    계정 삭제
                                                                </DropdownMenuItem>
                                                            </>
                                                        )}
                                                    </DropdownMenuContent>
                                                </DropdownMenu>
                                            </TableCell>
                                        </TableRow>
                                    ))
                                )}
                            </TableBody>
                        </Table>
                    </div>
                </div>
            </div>
            <CreateUserDialog
                open={isCreateDialogOpen}
                onOpenChange={setIsCreateDialogOpen}
                onUserCreated={fetchUsers}
            />
            <AlertDialog open={!!userToDelete} onOpenChange={(open) => !open && setUserToDelete(null)}>
                <AlertDialogContent className="bg-slate-900 border-slate-800 text-slate-100 rounded-2xl">
                    <AlertDialogHeader>
                        <AlertDialogTitle className="text-white">계정을 삭제하시겠습니까?</AlertDialogTitle>
                        <AlertDialogDescription className="text-slate-400">
                            사용자 '{userToDelete?.username}' 계정을 삭제합니다. 이 작업은 되돌릴 수 없습니다.
                        </AlertDialogDescription>
                    </AlertDialogHeader>
                    <AlertDialogFooter>
                        <AlertDialogCancel onClick={() => setUserToDelete(null)} className="rounded-lg">취소</AlertDialogCancel>
                        <AlertDialogAction
                            onClick={handleDeleteUser}
                            disabled={isDeleting}
                            className="bg-red-600 hover:bg-red-700 text-white rounded-lg"
                        >
                            {isDeleting ? <Loader className="w-4 h-4 animate-spin" /> : "삭제"}
                        </AlertDialogAction>
                    </AlertDialogFooter>
                </AlertDialogContent>
            </AlertDialog>
            <AlertDialog open={!!userToResetPassword} onOpenChange={(open) => !open && setUserToResetPassword(null)}>
                <AlertDialogContent className="bg-slate-900 border-slate-800 text-slate-100 rounded-2xl">
                    <AlertDialogHeader>
                        <AlertDialogTitle className="text-white">비밀번호를 초기화하시겠습니까?</AlertDialogTitle>
                        <AlertDialogDescription className="text-slate-400">
                            사용자 '{userToResetPassword?.username}'의 비밀번호를 임의의 값으로 초기화합니다.
                        </AlertDialogDescription>
                    </AlertDialogHeader>
                    <AlertDialogFooter>
                        <AlertDialogCancel onClick={() => setUserToResetPassword(null)} className="rounded-lg">취소</AlertDialogCancel>
                        <AlertDialogAction
                            onClick={handleResetPassword}
                            disabled={isResetting}
                            className="bg-orange-600 hover:bg-orange-700 text-white rounded-lg"
                        >
                            {isResetting ? <Loader className="w-4 h-4 animate-spin" /> : "초기화"}
                        </AlertDialogAction>
                    </AlertDialogFooter>
                </AlertDialogContent>
            </AlertDialog>

            {/* Password Reset Success Dialog */}
            <AlertDialog open={!!tempPassword} onOpenChange={(open) => {
                if (!open) {
                    setTempPassword(null);
                    setUserToResetPassword(null);
                }
            }}>
                <AlertDialogContent className="bg-slate-900 border-slate-800 text-slate-100 rounded-2xl max-w-md">
                    <AlertDialogHeader>
                        <AlertDialogTitle className="text-white flex items-center gap-2">
                            <Key className="w-5 h-5 text-orange-500" />
                            비밀번호 초기화 완료
                        </AlertDialogTitle>
                        <AlertDialogDescription className="text-slate-400">
                            사용자 <span className="text-white font-bold">'{userToResetPassword?.username}'</span>의 비밀번호가 아래와 같이 초기화되었습니다. 이 비밀번호는 다시 확인할 수 없으니 반드시 복사하여 사용자에게 전달해 주세요.
                        </AlertDialogDescription>
                    </AlertDialogHeader>
                    <div className="my-6 p-4 bg-slate-950 border border-slate-800 rounded-xl flex items-center justify-between group">
                        <code className="text-xl font-mono text-orange-400 tracking-wider">
                            {tempPassword}
                        </code>
                        <Button
                            variant="ghost"
                            size="icon"
                            onClick={copyToClipboard}
                            className="text-slate-500 hover:text-white hover:bg-slate-800 rounded-lg"
                        >
                            {copied ? <Check className="w-4 h-4 text-green-500" /> : <Copy className="w-4 h-4" />}
                        </Button>
                    </div>
                    <AlertDialogFooter>
                        <AlertDialogAction
                            onClick={() => {
                                setTempPassword(null);
                                setUserToResetPassword(null);
                            }}
                            className="bg-orange-600 hover:bg-orange-700 text-white rounded-lg w-full"
                        >
                            확인 및 닫기
                        </AlertDialogAction>
                    </AlertDialogFooter>
                </AlertDialogContent>
            </AlertDialog>
        </>
    );
}
