import React, { useState } from "react";
import LoginScreen from "./src/screens/LoginScreen";
import ModeSelectScreen from "./src/screens/ModeSelectScreen";
import KDSScreen from "./src/screens/KDSScreen";
import FloorPlanScreen from "./src/screens/FloorPlanScreen";
import OrderEntryScreen from "./src/screens/OrderEntryScreen";
import { getAccessToken } from "./src/lib/auth";
import { useOrderStore } from "./src/store/useOrderStore";

type AppScreen =
  | { name: "login" }
  | { name: "mode" }
  | { name: "kds" }
  | { name: "floor" }
  | { name: "order"; orderId: number };

export default function App() {
  const [screen, setScreen] = useState<AppScreen>({ name: "login" });
  const [role, setRole] = useState("");
  const restaurantId = useOrderStore((s) => s.restaurantId);
  const setRestaurantId = useOrderStore((s) => s.setRestaurantId);

  function handleLogin(r: string) {
    setRole(r);
    void setRestaurantId; // used when restaurant selection is added
    setScreen({ name: "mode" });
  }

  if (screen.name === "login") {
    return <LoginScreen onLogin={handleLogin} />;
  }

  if (screen.name === "mode") {
    return (
      <ModeSelectScreen
        onSelect={(mode) => setScreen({ name: mode === "kds" ? "kds" : "floor" })}
      />
    );
  }

  if (screen.name === "kds") {
    const token = getAccessToken() ?? "";
    return (
      <KDSScreen
        restaurantId={restaurantId}
        token={token}
      />
    );
  }

  if (screen.name === "floor") {
    return (
      <FloorPlanScreen
        restaurantId={restaurantId}
        onTableSelect={(_tableId, orderId) => {
          if (orderId) setScreen({ name: "order", orderId });
        }}
      />
    );
  }

  if (screen.name === "order") {
    return (
      <OrderEntryScreen
        orderId={screen.orderId}
        restaurantId={restaurantId}
        onBack={() => setScreen({ name: "floor" })}
      />
    );
  }

  return null;
}
