import Foundation
import StoreKit

/// Pro unlock — daily / monthly / yearly auto-renewable subscriptions.
/// Daily includes a 7-day free trial (configured in App Store Connect / StoreKit).
@MainActor
final class ProStore: ObservableObject {
    static let shared = ProStore()

    static let dailyId = "com.zezong.seal.pro.daily"
    static let monthlyId = "com.zezong.seal.pro.monthly"
    static let yearlyId = "com.zezong.seal.pro.yearly"
    static var productIds: [String] { [dailyId, monthlyId, yearlyId] }
    private static let unlockedKey = "stamplocal_pro_unlocked"

    @Published private(set) var isPro: Bool
    @Published private(set) var daily: Product?
    @Published private(set) var monthly: Product?
    @Published private(set) var yearly: Product?
    @Published var errorText = ""
    @Published var busy = false

    private var updatesTask: Task<Void, Never>?

    var dailyPriceText: String { daily?.displayPrice ?? "$0.30" }
    var monthlyPriceText: String { monthly?.displayPrice ?? "$3.99" }
    var yearlyPriceText: String { yearly?.displayPrice ?? "$18.99" }

    /// True when StoreKit reports an eligible intro offer (e.g. 7-day free) on daily.
    var dailyHasFreeTrial: Bool {
        guard let daily else { return true } // optimistic default until products load
        return daily.subscription?.introductoryOffer != nil
    }

    init() {
        isPro = UserDefaults.standard.bool(forKey: Self.unlockedKey)
        updatesTask = Task { await listenForTransactions() }
        Task {
            await loadProducts()
            await refreshEntitlements()
        }
    }

    deinit { updatesTask?.cancel() }

    func loadProducts() async {
        do {
            let products = try await Product.products(for: Self.productIds)
            daily = products.first { $0.id == Self.dailyId }
            monthly = products.first { $0.id == Self.monthlyId }
            yearly = products.first { $0.id == Self.yearlyId }
        } catch {
            errorText = error.localizedDescription
        }
    }

    func purchaseYearly() async { await purchase(yearly) }
    func purchaseMonthly() async { await purchase(monthly) }
    func purchaseDaily() async { await purchase(daily) }

    func purchase(_ product: Product?) async {
        errorText = ""
        busy = true
        defer { busy = false }
        do {
            if daily == nil && monthly == nil && yearly == nil { await loadProducts() }
            guard let product else {
                errorText = L10n.t("err.product")
                return
            }
            let result = try await product.purchase()
            switch result {
            case .success(let verification):
                let transaction = try checkVerified(verification)
                await refreshEntitlements()
                await transaction.finish()
            case .userCancelled, .pending:
                break
            @unknown default:
                break
            }
        } catch {
            errorText = error.localizedDescription
        }
    }

    func purchase() async { await purchaseYearly() }

    func restore() async {
        errorText = ""
        busy = true
        defer { busy = false }
        do {
            try await AppStore.sync()
            await refreshEntitlements()
            if !isPro {
                errorText = L10n.t("err.no_purchase")
            }
        } catch {
            errorText = error.localizedDescription
        }
    }

    func refreshEntitlements() async {
        var active = false
        for await result in Transaction.currentEntitlements {
            guard let t = try? checkVerified(result) else { continue }
            guard Self.productIds.contains(t.productID) else { continue }
            if t.revocationDate != nil { continue }
            if let exp = t.expirationDate {
                if exp > Date() { active = true }
            } else {
                active = true
            }
        }
        setPro(active)
    }

    #if DEBUG
    func unlockForDebug() { setPro(true) }
    #endif

    private func setPro(_ value: Bool) {
        UserDefaults.standard.set(value, forKey: Self.unlockedKey)
        isPro = value
    }

    private func checkVerified<T>(_ result: VerificationResult<T>) throws -> T {
        switch result {
        case .unverified:
            throw NSError(domain: "StampLocal", code: 10, userInfo: [
                NSLocalizedDescriptionKey: L10n.t("err.verify")
            ])
        case .verified(let safe):
            return safe
        }
    }

    private func listenForTransactions() async {
        for await result in Transaction.updates {
            if let t = try? checkVerified(result), Self.productIds.contains(t.productID) {
                await refreshEntitlements()
                await t.finish()
            }
        }
    }
}
