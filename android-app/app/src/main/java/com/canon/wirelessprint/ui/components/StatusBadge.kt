package com.canon.wirelessprint.ui.components

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.canon.wirelessprint.ui.theme.*

@Composable
fun StatusBadge(
    text: String,
    status: String,
    modifier: Modifier = Modifier
) {
    val (bgColor, textColor, dotColor) = when (status.lowercase()) {
        "completed", "ready", "online", "spooled" -> Triple(GreenSuccessLight, GreenSuccess, GreenSuccess)
        "processing", "accepted" -> Triple(SkyBlue, ElectricBlue, ElectricBlue)
        "offline", "waiting", "warning" -> Triple(YellowWarningLight, YellowWarning, YellowWarning)
        "failed", "error" -> Triple(RedErrorLight, RedError, RedError)
        else -> Triple(BackgroundLight, TextSecondary, TextMuted)
    }

    Box(
        modifier = modifier
            .background(bgColor, RoundedCornerShape(20.dp))
            .padding(horizontal = 10.dp, vertical = 4.dp),
        contentAlignment = Alignment.Center
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Box(
                modifier = Modifier
                    .size(6.dp)
                    .background(dotColor, CircleShape)
            )
            Spacer(modifier = Modifier.width(6.dp))
            Text(
                text = text,
                color = textColor,
                fontSize = 12.sp,
                fontWeight = FontWeight.SemiBold
            )
        }
    }
}
