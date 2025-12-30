import json
import os

raw_data = """Full name in Invoice	Short name	Slack ID
Dang Lam Tung	TungDL	U09REHG06L8
Bernard Merialdo	Merialdo	
Le Quang Nguyen	NguyenLQ	U03398AJF89
Tran Vu Duc	DucTV1	U08V03JNMGU
Vu Nguyen Minh Dat	DatVNM	U09NMAMHAV9
Ha Phuong Thao	ThaoHP	U05NARQ9ABA
Le Van Uyen Thao	ThaoLVU	UNKE9NZS7
Le Thi Phuong Thanh	ThanhLTP	
Duong Dat Thanh	ThanhDD1	
Duong Thuy Tien	TienDT	U0914C36E0J
Nguyen Hoang Huy Hoang	HoangNHH1	U0A2KEQDU0N
Huynh Le Bao Loc	LocHLB	U094F8JQEKA
Nguyen Hoang	HoangN	
Phan Cong Hoi	HoiPC	U06AD6ZL40G
Nguyen Thanh Phat	PhatNT1	U094RV81JKC
Pham Viet Ha	HaPV	U06FT33MAQG
Van The Huy	HuyVT	U0116GX8RRV
Tran Phan Quoc Dat	DatTPQ	U093S4V1E67
Truong Trong An	AnTT	U02QWMC87UP
Le Duc Anh	AnhLD	U02RML10YV8
Nguyen Xuan Vinh Phu	PhuNXV	U034W16P1C6
Mai Quoc Van	VanMQ	U03HS07HDD1
Tran Nguyen Hong Quan	QuanTNH	U056U8THU86
Vo Xuan Anh Khoi	KhoiVXAy	
Nguyen Thanh Phuc	PhucNT	
Tran Huynh Huy Dang	DangTHH	
Nguyen Hoang Huy	HuyNH1	U07APTKC476
Le Tuan Anh	AnhLT	U07KD3PTR0X
Le Thi Ngoc Tho	ThoLTN	
Chiem Tri Quang	QuangCT	UV5L70YEM
Nguyen Thi Thu Huong	HuongNTT1	U06NQE80BHP
Lam Vinh Hoai	HoaiLV	U091Q6U0P53
Bui Nguyen Tyna	TynaBN	
Le Ho Anh Duc	DucLHA	
Alejandro Lopez	Ale	
Antonio Brasolin	Antonio	
Doan Cong Tri	TriDC1	
Le Tam Anh	AnhLT1	
Nguyen Tan Duc	DucNT	U07U2A98JLW
Dau Hoang Linh	LinhDH	
Nguyen Trong Nghia	NghiaNT	U0809Q6LT6W
Nguyen Dang Khoa	KhoaND	U08G18B595H
Huynh Huy Man	ManHH	U08HED5QTNG
Nguyen Kieu Vinh	VinhNK	
Vo Hoang Nguyen	NguyenVH	U08PMQV941E
Vu Thanh Trung	TrungVT	
Le Hai Duong	DuongLH	U08U0RJCX0V
Phan Nguyen Trung	TrungPN	U07SZP30KJ8
Nguyen Quoc Viet	VietNQ	U095DS9GWNL
Phuong Tan Thanh	ThanhPT	U0944QQVD9B
Tran Huynh Duy Dang	DangTHD	U093UDGVDE2
Hoang Thanh Vy	VyHT	
Bui Tran Cong Minh	MinhBTC	
Thai Triet Pho	PhoTT1	
Huynh Nhut Hai	HaiHN	U09DTBN0S79
Nguyen Van Khanh Trinh	TrinhNVK	
Nguyen Tran Hieu	HieuNT	U09TQ2X4VRD
Nguyen Thi Bao Tram	TramNTB	U09UJD060MP
Dao Thi Bich Thao	ThaoDTB	U09NAV6CACD
Huynh Tieu Mi	MiHT	U0A30E98341
Nguyen Hoang Huy Hoang	HoangNHH1	U0A2KEQDU0N
Nguyen Doan Tan Anh	AnhNDT	
Pham Minh Duc	DucPM	"""


def main():
    members = []
    lines = raw_data.strip().split("\n")
    # Skip header
    for line in lines[1:]:
        parts = line.split("\t")
        if len(parts) < 3:
            # Fallback for spaces? User input looks like tabs but copy-paste might be spaces.
            # "Dang Lam Tung	TungDL	U09REHG06L8" - looks tabbed.
            # If split by tab fails to give 3 parts, try strict logic.
            # Actually, "Bernard Merialdo	Merialdo" -> 2 tabs? "Merialdo\t" ?
            # If there is no ID, it might be "Name\tShort\t".
            # Or "Name\tShort".
            pass

        # Robust parsing
        # Try to find the Last token being "U..." ?
        # But Slack IDs are U... or W...
        # The prompt shows "U09..."

        # Let's trust tab split first.
        cols = line.split("\t")
        full_name = cols[0].strip()

        slack_id = ""
        if len(cols) >= 3:
            slack_id = cols[2].strip()

        if not slack_id:
            continue

        members.append(
            {"slack_id": slack_id, "full_name": full_name, "leave_balance": 0.0}
        )

    # Deduplicate by slack_id?
    unique_members = {m["slack_id"]: m for m in members}.values()

    out_path = os.path.join("data", "members.json")
    with open(out_path, "w") as f:
        json.dump(list(unique_members), f, indent=4)

    print(f"Updated {out_path} with {len(unique_members)} users.")


if __name__ == "__main__":
    main()
