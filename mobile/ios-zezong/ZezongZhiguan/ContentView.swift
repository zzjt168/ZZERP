import SwiftUI

struct ContentView: View {
    @EnvironmentObject private var model: ServerModel
    @State private var showSettings = false

    var body: some View {
        NavigationStack {
            WebContainer(url: model.homeURL)
                .ignoresSafeArea(edges: .bottom)
                .navigationTitle("ZZERP")
                .navigationBarTitleDisplayMode(.inline)
                .toolbar {
                    ToolbarItem(placement: .topBarTrailing) {
                        Button {
                            showSettings = true
                        } label: {
                            Image(systemName: "gearshape")
                        }
                    }
                }
                .sheet(isPresented: $showSettings) {
                    SettingsView(model: model)
                }
        }
    }
}

struct SettingsView: View {
    @ObservedObject var model: ServerModel
    @Environment(\.dismiss) private var dismiss
    @State private var draft: String = ""

    var body: some View {
        NavigationStack {
            Form {
                Section("服务器地址") {
                    TextField("https://cn.zzjt.net:8443/web", text: $draft)
                        .textInputAutocapitalization(.never)
                        .keyboardType(.URL)
                        .autocorrectionDisabled()
                    HStack {
                        Button("恢复默认 Wi‑Fi 地址") {
                            model.resetToWifi()
                            draft = model.homeURL.absoluteString
                        }
                        Spacer()
                        Button("恢复公网地址") {
                            model.resetToPublic()
                            draft = model.homeURL.absoluteString
                        }
                    }
                }
                Section {
                    Text("公网地址：https://cn.zzjt.net:8443/web\n\n手机与 Mac 同一 Wi‑Fi 时可使用局域网地址：http://192.168.2.114:8765/")
                        .font(.footnote)
                        .foregroundStyle(.secondary)
                }
            }
            .navigationTitle("设置")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("关闭") { dismiss() }
                }
                ToolbarItem(placement: .confirmationAction) {
                    Button("保存") {
                        if let url = URL(string: draft.trimmingCharacters(in: .whitespacesAndNewlines)),
                           url.scheme?.hasPrefix("http") == true {
                            model.homeURL = url
                        }
                        dismiss()
                    }
                }
            }
            .onAppear { draft = model.homeURL.absoluteString }
        }
    }
}
