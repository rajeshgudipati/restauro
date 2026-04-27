import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import AppLayout, { TopBar } from "../../components/layout/AppLayout";
import { api } from "../../lib/api";
import type { MenuVersion, ActivateVersionResponse } from "../../types/api";
import { cn } from "../../lib/utils";

function useRestaurantId(): number {
  // In a real multi-tenant system this would come from user context / URL param.
  // For Build 2 we use a static ID; Build 3+ will resolve from JWT tenant.
  return 1;
}

export default function MenuVersionsPage() {
  const restaurantId = useRestaurantId();
  const qc = useQueryClient();

  const { data: versions = [], isLoading } = useQuery<MenuVersion[]>({
    queryKey: ["menu-versions", restaurantId],
    queryFn: async () => {
      const resp = await api.get<MenuVersion[]>(
        `/api/menus?restaurant_id=${restaurantId}`,
      );
      return resp.data;
    },
  });

  const activate = useMutation({
    mutationFn: async (versionId: number) => {
      const resp = await api.post<ActivateVersionResponse>(
        `/api/menus/${versionId}/activate`,
      );
      return resp.data;
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: ["menu-versions"] }),
  });

  return (
    <AppLayout>
      <TopBar
        breadcrumb={
          <>
            Menu › <strong>Menu Versions</strong>
          </>
        }
        actions={
          <a
            href="/menu/intake"
            className="bg-primary-800 hover:bg-primary-900 text-white text-xs font-semibold px-3 py-1.5 rounded-lg transition-colors"
          >
            + New Version
          </a>
        }
      />
      <div className="flex-1 overflow-y-auto p-6">
        {isLoading ? (
          <div className="text-slate-400 text-sm">Loading…</div>
        ) : versions.length === 0 ? (
          <EmptyState />
        ) : (
          <div className="flex flex-col gap-3">
            {versions.map((v) => (
              <VersionCard
                key={v.id}
                version={v}
                onActivate={() => activate.mutate(v.id)}
                activating={activate.isPending}
              />
            ))}
          </div>
        )}
      </div>
    </AppLayout>
  );
}

function VersionCard({
  version,
  onActivate,
  activating,
}: {
  version: MenuVersion;
  onActivate: () => void;
  activating: boolean;
}) {
  const isActive = version.status === "active";
  const isDraft = version.status === "draft";
  const isArchived = version.status === "archived";

  return (
    <div
      className={cn(
        "card flex items-center justify-between",
        isActive && "border-ok bg-ok-lt",
        isArchived && "opacity-60",
      )}
    >
      <div className="flex items-center gap-3">
        <StatusBadge status={version.status} />
        <div>
          <div className="font-bold text-slate-900">{version.name}</div>
          <div className="text-xs text-slate-500 mt-0.5">
            ID #{version.id} · {version.status}
          </div>
        </div>
      </div>
      <div className="flex items-center gap-2">
        {isDraft && (
          <button
            onClick={onActivate}
            disabled={activating}
            className="bg-primary-800 hover:bg-primary-900 disabled:opacity-50 text-white text-xs font-semibold px-3 py-1.5 rounded-lg transition-colors"
          >
            Activate
          </button>
        )}
        {isActive && (
          <a
            href={`/api/menus/${version.id}/qr-code`}
            target="_blank"
            rel="noreferrer"
            className="border border-slate-300 hover:bg-slate-50 text-xs font-medium px-3 py-1.5 rounded-lg transition-colors"
          >
            📲 QR Code
          </a>
        )}
        <a
          href={`/menu/versions/${version.id}/bom`}
          className="border border-slate-300 hover:bg-slate-50 text-xs font-medium px-3 py-1.5 rounded-lg transition-colors"
        >
          🧪 BOM Review
        </a>
      </div>
    </div>
  );
}

function StatusBadge({ status }: { status: MenuVersion["status"] }) {
  if (status === "active")
    return <span className="badge-ok">🟢 ACTIVE</span>;
  if (status === "draft")
    return <span className="badge-gray">📝 DRAFT</span>;
  return <span className="badge-gray">🗃 ARCHIVED</span>;
}

function EmptyState() {
  return (
    <div className="card text-center py-16">
      <div className="text-4xl mb-3">🍽️</div>
      <div className="font-bold text-slate-700 mb-2">No menu versions yet</div>
      <div className="text-slate-500 text-sm mb-5">
        Upload your menu to get started — AI will validate and structure it for
        you.
      </div>
      <a
        href="/menu/intake"
        className="inline-block bg-primary-800 hover:bg-primary-900 text-white text-sm font-semibold px-5 py-2.5 rounded-lg transition-colors"
      >
        Upload First Menu
      </a>
    </div>
  );
}
