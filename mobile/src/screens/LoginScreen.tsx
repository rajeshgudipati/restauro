import React, { useState } from "react";
import {
  View,
  Text,
  TextInput,
  TouchableOpacity,
  StyleSheet,
  Alert,
} from "react-native";
import { login, setAuthToken } from "../lib/api";

interface Props {
  onLogin: (role: string) => void;
}

export default function LoginScreen({ onLogin }: Props) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleLogin() {
    if (!email || !password) return;
    setLoading(true);
    try {
      const data = await login(email, password);
      setAuthToken(data.access_token);
      onLogin(data.role);
    } catch {
      Alert.alert("Login failed", "Check your credentials and try again.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <View style={s.container}>
      <Text style={s.logo}>🍽️ Restauro</Text>
      <View style={s.card}>
        <TextInput
          style={s.input}
          placeholder="Email"
          placeholderTextColor="#64748b"
          value={email}
          onChangeText={setEmail}
          autoCapitalize="none"
          keyboardType="email-address"
        />
        <TextInput
          style={s.input}
          placeholder="Password"
          placeholderTextColor="#64748b"
          value={password}
          onChangeText={setPassword}
          secureTextEntry
        />
        <TouchableOpacity
          style={[s.btn, loading && s.btnDisabled]}
          onPress={handleLogin}
          disabled={loading}
        >
          <Text style={s.btnText}>{loading ? "Signing in…" : "Sign In"}</Text>
        </TouchableOpacity>
      </View>
    </View>
  );
}

const s = StyleSheet.create({
  container: {
    flex: 1, backgroundColor: "#0f172a",
    alignItems: "center", justifyContent: "center", padding: 24,
  },
  logo: { fontSize: 32, fontWeight: "900", color: "#fff", marginBottom: 32 },
  card: {
    width: "100%", maxWidth: 360, backgroundColor: "#1e293b",
    borderRadius: 16, padding: 24, gap: 12,
  },
  input: {
    backgroundColor: "#334155", borderRadius: 10, paddingHorizontal: 16,
    paddingVertical: 12, color: "#fff", fontSize: 16,
  },
  btn: {
    backgroundColor: "#6366f1", borderRadius: 12, paddingVertical: 14,
    alignItems: "center", marginTop: 4,
  },
  btnDisabled: { opacity: 0.5 },
  btnText: { color: "#fff", fontWeight: "700", fontSize: 16 },
});
