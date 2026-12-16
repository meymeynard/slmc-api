"""Unit tests for SLMC HTML parsing and metadata extraction."""

import unittest

from slmc_api.parser import extract_token, extract_total, parse_doctors, parse_metadata

SAMPLE_HTML = """
<!DOCTYPE HTML>
<html>
<head><title>SLMC Doctors Inquiry</title></head>
<body>
<script>
var token ="14198161455549891639";
</script>
<input type="hidden" id="navInfoTotal" value="3339"/>
<select id="doctorSpecialty">
  <option value=""></option>
  <option value="CARDIO">CARDIOLOGY</option>
  <option value="PEDIA">PEDIATRICS</option>
</select>
<select id="doctorSubSpecialty">
  <option value=""></option>
  <option id="PEDIA" value="PEDIATRIC ENDOCRINOLOGY">PEDIATRIC ENDOCRINOLOGY</option>
</select>
<select id="doctorHmo">
  <option value=""></option>
  <option id="HMO_QC" value="HDS">HEALTH DELIVERY SYSTEM</option>
</select>
<select id="doctorHospital">
  <option id="BOTH" value="BOTH">All Locations</option>
  <option id="QC" value="QC">Quezon City</option>
</select>
<select id="doctorLeave">
  <option value="0">All Doctors</option>
  <option value="1">On Leave</option>
</select>

<div class="article">
  <div class="view-doctor colL">
<!-- <img id="1008" src="/images/DocImages/1008.jpg" alt="1008.jpg" class="colL"/> -->
    <div class="doctor-info colL">
      <div class="nsd">
        <h2>LORNA&nbsp;RAMOS</h2>
        <h1 class="hdlight">ABAD  </h1>
      </div>
      <div class="specialization">
        <ul>
          <li><h4>PEDIATRICS-PEDIATRIC ENDOCRINOLOGY</h4></li>
        </ul>
      </div>
      <div style="margin-top:.5em">
        <h4>HMO Accreditation:</h4>
        <ul>
          <li>HEALTH DELIVERY SYSTEM,INC (FLEXICARE) - QC</li>
        </ul>
      </div>
    </div>
  </div>
  <div class="view-schedule">
    <h3>Clinic Schedule</h3>
    <h4 class="sched-place hdlight">Quezon City</h4>
    <h4>Bldg/Room no.</h4>
    <p>MAB 523</p>
    <h4>Time Day</h4>
    <p>Mon 03:00 PM - 05:00 PM<br>Tue Wed Thu Fri Sat (By appointment)<br></p>
    <h4>Office number/Location</h4>
    <p>8-7230101 L6523</p>
    <h4>Secretary's Contact Number</h4>
    <p>+639178588264</p>
    <h4 class="sched-place hdlight">Teleconsult</h4>
    <h4>Time Day</h4>
    <p> (By appointment)<br></p>
    <h4>Call for Appointment</h4>
    <p>09953866456</p>
  </div>
</div>
</body>
</html>
"""


class ParserTestCase(unittest.TestCase):
    def test_extract_token_and_total(self) -> None:
        self.assertEqual(extract_token(SAMPLE_HTML), "14198161455549891639")
        self.assertEqual(extract_total(SAMPLE_HTML), 3339)

    def test_parse_doctors(self) -> None:
        doctors = parse_doctors(SAMPLE_HTML)
        self.assertEqual(len(doctors), 1)
        doc = doctors[0]
        self.assertEqual(doc.doctor_code, "1008")
        self.assertEqual(doc.first_name, "LORNA RAMOS")
        self.assertEqual(doc.last_name, "ABAD")
        self.assertEqual(doc.full_name, "LORNA RAMOS ABAD")
        self.assertEqual(doc.specializations, ["PEDIATRICS-PEDIATRIC ENDOCRINOLOGY"])
        self.assertEqual(doc.hmos, ["HEALTH DELIVERY SYSTEM,INC (FLEXICARE) - QC"])
        self.assertEqual(len(doc.schedules), 2)

        qc = doc.schedules[0]
        self.assertEqual(qc.location, "Quezon City")
        self.assertEqual(qc.room, "MAB 523")
        self.assertEqual(
            qc.schedule,
            ["Mon 03:00 PM - 05:00 PM", "Tue Wed Thu Fri Sat (By appointment)"],
        )
        self.assertEqual(qc.office_number, "8-7230101 L6523")
        self.assertEqual(qc.secretary_contact, "+639178588264")

        tele = doc.schedules[1]
        self.assertEqual(tele.location, "Teleconsult")
        self.assertEqual(tele.schedule, ["(By appointment)"])
        self.assertEqual(tele.appointment_contact, "09953866456")

    def test_parse_metadata(self) -> None:
        meta = parse_metadata(SAMPLE_HTML)
        self.assertEqual(meta.specialties, {"CARDIO": "CARDIOLOGY", "PEDIA": "PEDIATRICS"})
        self.assertEqual(meta.sub_specialties, {"PEDIA": ["PEDIATRIC ENDOCRINOLOGY"]})
        self.assertEqual(
            meta.hmos,
            {"QC": [{"code": "HDS", "name": "HEALTH DELIVERY SYSTEM"}]},
        )
        self.assertEqual(meta.hospitals, {"BOTH": "All Locations", "QC": "Quezon City"})
        self.assertEqual(meta.leave_statuses, {"0": "All Doctors", "1": "On Leave"})


if __name__ == "__main__":
    unittest.main()
