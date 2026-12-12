import { useMembers } from "../../hooks/useMembers";


export function MembersList({serverId}) {
    const { members, onlineIds, loading, error } = useMembers(serverId);
    console.log({ members, onlineIds, loading, error });
    return (
        <div>
        </div>
    );
};