import SwiftUI

/// 本机登录门槛——与安卓版同一账号，降低安装包外泄后被外人直接使用的风险
enum SealAuth {
    private static let key = "zezong_seal_logged_in"
    static let user = "admin"
    static let password = "zz123456"

    static var isLoggedIn: Bool {
        get { UserDefaults.standard.bool(forKey: key) }
        set { UserDefaults.standard.set(newValue, forKey: key) }
    }

    static func login(user: String, password: String) -> Bool {
        let ok = user.trimmingCharacters(in: .whitespacesAndNewlines) == Self.user
            && password == Self.password
        if ok { isLoggedIn = true }
        return ok
    }

    static func logout() {
        isLoggedIn = false
    }
}

struct LoginView: View {
    @Binding var loggedIn: Bool
    @State private var user = SealAuth.user
    @State private var password = ""
    @State private var err = ""

    var body: some View {
        ZStack {
            Color(white: 0.96).ignoresSafeArea()
            VStack(spacing: 16) {
                if let img = UIImage(named: "AppIcon") {
                    Image(uiImage: img)
                        .resizable()
                        .scaledToFit()
                        .frame(width: 88, height: 88)
                        .clipShape(RoundedRectangle(cornerRadius: 18))
                } else {
                    Image(systemName: "checkmark.seal.fill")
                        .font(.system(size: 56))
                        .foregroundStyle(Color(red: 0.12, green: 0.23, blue: 0.54))
                }
                Text("泽众盖章扫描工具")
                    .font(.title2.bold())
                    .foregroundStyle(Color(red: 0.12, green: 0.23, blue: 0.54))
                Text("公司内部使用 · 请登录后盖章")
                    .font(.subheadline)
                    .foregroundStyle(.secondary)

                VStack(spacing: 12) {
                    TextField("用户名", text: $user)
                        .textInputAutocapitalization(.never)
                        .autocorrectionDisabled()
                        .padding(12)
                        .background(Color.white)
                        .clipShape(RoundedRectangle(cornerRadius: 10))
                    SecureField("密码", text: $password)
                        .padding(12)
                        .background(Color.white)
                        .clipShape(RoundedRectangle(cornerRadius: 10))
                }
                .padding(.top, 20)

                if !err.isEmpty {
                    Text(err)
                        .font(.footnote)
                        .foregroundStyle(Color(red: 0.75, green: 0.12, blue: 0.16))
                        .frame(maxWidth: .infinity, alignment: .leading)
                }

                Button {
                    if SealAuth.login(user: user, password: password) {
                        loggedIn = true
                    } else {
                        err = "账号或密码不对，请找公司管理员"
                    }
                } label: {
                    Text("登录")
                        .font(.headline)
                        .frame(maxWidth: .infinity)
                        .padding(.vertical, 14)
                }
                .buttonStyle(.borderedProminent)
                .tint(Color(red: 0.12, green: 0.23, blue: 0.54))

                Spacer()
            }
            .padding(28)
        }
    }
}
