"use client";

import { useState } from "react";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogFooter,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Loader } from "lucide-react";
import api from "@/lib/api";

interface CreateUserDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onUserCreated: () => void;
}

export function CreateUserDialog({ open, onOpenChange, onUserCreated }: CreateUserDialogProps) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [roles, setRoles] = useState("operator");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);

    try {
      await api.post("/api/v1/admin/users", {
        username,
        password,
        roles: roles.split(",").map(r => r.trim()),
      });
      onUserCreated();
      onOpenChange(false);
    } catch (err: any) {
      const errorMessage = err.response?.data?.detail || "사용자 생성에 실패했습니다.";
      setError(errorMessage);
      console.error(err);
    } finally {
      setLoading(false);
    }
  };
  
  // Reset state when dialog is closed
  const handleOpenChange = (isOpen: boolean) => {
    if (!isOpen) {
        setUsername("");
        setPassword("");
        setRoles("operator");
        setError(null);
        setLoading(false);
    }
    onOpenChange(isOpen);
  }

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogContent className="bg-slate-900 border-slate-800 text-slate-100 rounded-2xl">
        <DialogHeader>
          <DialogTitle className="text-white text-2xl font-bold">새 사용자 생성</DialogTitle>
          <DialogDescription className="text-slate-400">
            새로운 사용자의 정보를 입력하세요. 
          </DialogDescription>
        </DialogHeader>
        <form onSubmit={handleSubmit} className="space-y-6 py-4">
          <div className="space-y-2">
            <Label htmlFor="username">사용자명</Label>
            <Input
              id="username"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              required
              className="bg-slate-800 border-slate-700 rounded-lg h-12"
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="password">초기 비밀번호</Label>
            <Input
              id="password"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="미입력 시 임의의 비밀번호 생성"
              className="bg-slate-800 border-slate-700 rounded-lg h-12"
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="roles">권한 (쉼표로 구분)</Label>
            <Input
              id="roles"
              value={roles}
              onChange={(e) => setRoles(e.target.value)}
              required
              className="bg-slate-800 border-slate-700 rounded-lg h-12"
            />
          </div>
          {error && <p className="text-sm text-red-500">{error}</p>}
          <DialogFooter className="!mt-8">
            <Button type="button" variant="ghost" onClick={() => handleOpenChange(false)} className="rounded-lg">
              취소
            </Button>
            <Button type="submit" className="bg-orange-500 hover:bg-orange-600 rounded-lg min-w-[80px]" disabled={loading}>
              {loading ? <Loader className="w-4 h-4 animate-spin" /> : "생성"}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
