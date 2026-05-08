import React from "react";
import { View, Text, TouchableOpacity, StyleSheet } from "react-native";

interface Props {
  onSelect: (mode: "pos" | "kds") => void;
}

export default function ModeSelectScreen({ onSelect }: Props) {
  return (
    <View style={s.container}>
      <Text style={s.title}>Choose Mode</Text>
      <View style={s.row}>
        <TouchableOpacity style={[s.card, s.posCard]} onPress={() => onSelect("pos")}>
          <Text style={s.icon}>🪑</Text>
          <Text style={s.cardTitle}>POS</Text>
          <Text style={s.cardSub}>Table service &amp; payments</Text>
        </TouchableOpacity>
        <TouchableOpacity style={[s.card, s.kdsCard]} onPress={() => onSelect("kds")}>
          <Text style={s.icon}>🍳</Text>
          <Text style={s.cardTitle}>KDS</Text>
          <Text style={s.cardSub}>Kitchen display</Text>
        </TouchableOpacity>
      </View>
    </View>
  );
}

const s = StyleSheet.create({
  container: {
    flex: 1, backgroundColor: "#0f172a",
    alignItems: "center", justifyContent: "center", padding: 32,
  },
  title: {
    fontSize: 28, fontWeight: "900", color: "#fff", marginBottom: 40,
  },
  row: { flexDirection: "row", gap: 20 },
  card: {
    flex: 1, borderRadius: 20, padding: 28,
    alignItems: "center", gap: 8,
  },
  posCard: { backgroundColor: "#1e293b", borderWidth: 2, borderColor: "#6366f1" },
  kdsCard: { backgroundColor: "#1e293b", borderWidth: 2, borderColor: "#f59e0b" },
  icon: { fontSize: 40 },
  cardTitle: { fontSize: 22, fontWeight: "800", color: "#fff" },
  cardSub: { fontSize: 13, color: "#94a3b8", textAlign: "center" },
});
