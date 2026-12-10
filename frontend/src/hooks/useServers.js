import { useContext } from "react";
import { ServersContext } from "../context/servers-context";

export const useServers = () => useContext(ServersContext);
