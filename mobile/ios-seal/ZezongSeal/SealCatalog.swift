import Foundation
import UIKit

/// Kept for reference only; commercial app uses UserSealStore.
struct SealItem: Identifiable, Hashable {
    let id: String
    let short: String
    let name: String
    let kind: String
    let image: UIImage
}
